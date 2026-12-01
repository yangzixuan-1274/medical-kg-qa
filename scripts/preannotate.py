# -*- coding: utf-8 -*-
"""
40 条标注预生成（规则法 + 大模型法双路抽取，输出对照草稿）

用法：
  python preannotate.py                # 全量 40 条
  python preannotate.py --limit 5      # 只跑前 5 条（试跑）
  python preannotate.py --no-llm       # 只跑规则路
  python preannotate.py --resume       # 跳过已完成的 qa_id 续跑
大模型结果与规则结果都保留，便于人工审改时对照取舍。
"""
import os
import sys
import csv
import json
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TEMPLATE = os.path.join(BASE, "data", "annotation", "annotation_template.csv")
OUT = os.path.join(BASE, "data", "annotation", "annotation_draft.csv")

csv.field_size_limit(2 ** 31 - 1)

REL_MAP = {"RECOMMENDS_EXAM": "REQUIRES_EXAM"}
ANSWER_LIMIT = 800  # 答案过长时截断，控制大模型耗时

FIELDS = [
    "qa_id", "group", "department", "question", "answer",
    "rule_entities", "rule_relations",
    "llm_entities", "llm_relations",
    "draft_entities", "draft_relations", "draft_relations_json", "note",
]


def _ents_str(ents):
    """实体列表 → '标准名(Type)'，用分号分隔。"""
    seen, out = set(), []
    for e in ents:
        key = (e.get("standard_name") or e.get("text"), e.get("type"))
        if key in seen:
            continue
        seen.add(key)
        out.append(f"{key[0]}({key[1]})")
    return ";".join(out)


def _rels_str(rels):
    """关系列表 → 'head-rel->tail'，用分号分隔。"""
    seen, out = set(), []
    for r in rels:
        key = (r.get("head"), r.get("rel"), r.get("tail"))
        if key in seen:
            continue
        seen.add(key)
        out.append(f"{key[0]}-{key[1]}->{key[2]}")
    return ";".join(out)


def _dedup_ents(*groups):
    seen, out = set(), []
    for g in groups:
        for e in g:
            key = (e.get("standard_name") or e.get("text"), e.get("type"))
            if key in seen:
                continue
            seen.add(key)
            out.append({"text": e.get("text") or key[0], "type": key[1], "standard_name": key[0]})
    return out


def _dedup_rels(*groups):
    """后传入的优先保留（调用时把大模型结果放最后，其证据更准）。"""
    best = {}
    order = []
    for g in groups:
        for r in g:
            key = (r.get("head"), r.get("rel"), r.get("tail"))
            if key not in best:
                order.append(key)
                best[key] = r
            else:
                best[key] = r
    return [best[k] for k in order]


def _merge_short_into_long(ents, rels):
    """同类型下，若短名是长名的子串，则把短名归并到长名（如 湿疹 → 肛门湿疹）。
    规则法按词典最长匹配，词表里没有完整疾病名时会漏出短名，此处收敛。"""
    by_type = {}
    for e in ents:
        by_type.setdefault(e["type"], set()).add(e["standard_name"])

    mapping = {}
    for typ, names in by_type.items():
        for short in names:
            for long in names:
                if short != long and len(short) < len(long) and short in long:
                    mapping[(short, typ)] = long
                    break

    if not mapping:
        return ents, rels

    name2type = {e["standard_name"]: e["type"] for e in ents}

    for e in ents:
        key = (e["standard_name"], e["type"])
        if key in mapping:
            e["standard_name"] = mapping[key]

    for r in rels:
        for side in ("head", "tail"):
            nm = r.get(side)
            typ = name2type.get(nm)
            if typ and (nm, typ) in mapping:
                r[side] = mapping[(nm, typ)]

    # 归并后可能产生重复，重新去重
    ents = _dedup_ents(ents)
    rels = _dedup_rels(rels)
    return ents, rels


def run_rule(text, question, lex, ordered):
    from rule_ner import rule_ner
    from rule_re import rule_re
    mentions = rule_ner(text, lex, ordered)
    ents = [{"text": m["text"], "type": m["type"], "standard_name": m["standard_name"]} for m in mentions]
    rels = rule_re(text, mentions, question)
    for r in rels:
        r["rel"] = REL_MAP.get(r["rel"], r["rel"])
    return ents, rels


def run_llm(text, retries=1):
    """大模型双路抽取；单次超时/网络异常自动重试，最终仍失败则记录原因。"""
    last = ""
    for attempt in range(retries + 1):
        try:
            from llm_extract import extract
            r = extract(text)
            return r.get("entities", []), r.get("relations", []), ""
        except Exception as e:
            last = f"大模型失败(第{attempt + 1}次): {e}"
    return [], [], last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--model", default="", help="覆盖 LLM_MODEL，如 deepseek-v4.1-flash（更快）")
    ap.add_argument("--timeout", type=int, default=0, help="覆盖 LLM_TIMEOUT 秒")
    args = ap.parse_args()

    if args.model:
        os.environ["LLM_MODEL"] = args.model
    if args.timeout:
        os.environ["LLM_TIMEOUT"] = str(args.timeout)
    print(f"模型: {os.environ.get('LLM_MODEL', '(config/.env)')}，超时: {os.environ.get('LLM_TIMEOUT', '120')}s")

    rows = list(csv.DictReader(open(TEMPLATE, encoding="utf-8-sig")))
    done = {}
    if args.resume and os.path.exists(OUT):
        for r in csv.DictReader(open(OUT, encoding="utf-8-sig")):
            # 只有「无报错且抽到内容」才算完成，超时失败的要重跑
            if not r.get("note") and (r.get("draft_entities") or r.get("draft_relations")):
                done[r["qa_id"]] = r
        print(f"续跑：已有 {len(done)} 条有效结果")

    if args.limit:
        rows = rows[: args.limit]

    from rule_ner import load_dict
    lex, ordered = load_dict()

    results = dict(done)
    total = len(rows)
    for i, row in enumerate(rows, 1):
        qid = row["qa_id"]
        if qid in results:
            print(f"[{i}/{total}] {qid} 跳过（已完成）")
            continue

        answer = (row["answer"] or "")[:ANSWER_LIMIT]
        text = (row["question"] or "") + "\n" + answer
        note = ""

        r_ents, r_rels = run_rule(text, row["question"], lex, ordered)
        if args.no_llm:
            l_ents, l_rels = [], []
        else:
            l_ents, l_rels, err = run_llm(text)
            if err:
                note = err

        d_ents = _dedup_ents(r_ents, l_ents)
        d_rels = _dedup_rels(r_rels, l_rels)
        d_ents, d_rels = _merge_short_into_long(d_ents, d_rels)

        results[qid] = {
            "qa_id": qid,
            "group": row["group"],
            "department": row["department"],
            "question": row["question"],
            "answer": row["answer"],
            "rule_entities": _ents_str(r_ents),
            "rule_relations": _rels_str(r_rels),
            "llm_entities": _ents_str(l_ents),
            "llm_relations": _rels_str(l_rels),
            "draft_entities": _ents_str(d_ents),
            "draft_relations": _rels_str(d_rels),
            "draft_relations_json": json.dumps(d_rels, ensure_ascii=False),
            "note": note,
        }

        # 每完成一条整体落盘，便于中断续跑
        with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            for r in rows:
                if r["qa_id"] in results:
                    w.writerow(results[r["qa_id"]])
        n_ent = len(d_ents)
        n_rel = len(d_rels)
        print(f"[{i}/{total}] {qid} 实体 {n_ent} 关系 {n_rel} {('| ' + note) if note else ''}")

    print(f"\n完成：{len(results)} 条 → {OUT}")


if __name__ == "__main__":
    main()
