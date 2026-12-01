# -*- coding: utf-8 -*-
"""
疾病间关系补充抽取：HAS_COMPLICATION（并发症）/ SIMILAR_TO（相似易混）

用法：
  python disease_relations.py            # 全量
  python disease_relations.py --limit 50000
现有 rule_re 只覆盖「疾病-症状/药物/检查/科室」四类，疾病间关系无实例，导致质量分 R 维偏低；本脚本只抽「同句内 疾病 + 触发词 + 疾病」，触发词必须夹在两个实体之间，压噪声；输出 data/processed/extra_edges.csv，供人工抽样确认后再入库。
"""
import os
import sys
import csv
import re
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
QA = os.path.join(BASE, "data", "processed", "qa_clean.csv")
OUT = os.path.join(BASE, "data", "processed", "extra_edges.csv")

csv.field_size_limit(2 ** 31 - 1)

COMP_FORWARD = ["并发", "合并症", "并发症"]   # 原发病 + 并发/并发症 + 并发症
COMP_REVERSE = ["继发于"]                      # A 继发于 B ⇒ B 是原发病，边方向反转
SIM_PAT = ["类似", "相似", "相像", "鉴别", "区分", "混淆"]

WIN_BEFORE = 10   # head 允许离触发词的最大距离（字）
WIN_AFTER = 20    # tail 允许离触发词的最大距离（字）
SIM_WIN = 15      # SIMILAR_TO 触发词前后窗口

SENT_RE = re.compile(r"[^。！？!?；;\n]+")

# 疾病名与触发词之间若出现列举连接词，说明触发词修饰的是一串并列成分，方向不可靠
LIST_CONN = ("、", "和", "等", "或", "以及")


def _clean_bridge(bridge):
    return not any(c in bridge for c in LIST_CONN)


def _sentence_mentions(sent, ner):
    return sorted(ner(sent), key=lambda m: m["start"])


def _extract_from_sentence(sent, ner, seen, qid=""):
    """seen: dict(key -> edge)，用于跨句去重与证据计数（support）。"""
    out = []

    def _add(head, rel, tail, sent_text):
        key = (head, rel, tail)
        if key in seen:
            seen[key]["support"] += 1
            return
        e = {
            "head": head,
            "rel": rel,
            "tail": tail,
            "evidence": sent_text.strip("，。,. ")[:200],
            "scope": "general",
            "support": 1,
            "qa_id": qid,
        }
        seen[key] = e
        out.append(e)

    mentions = _sentence_mentions(sent, ner)
    if len(mentions) < 2:
        return out
    diseases = [m for m in mentions if m["type"] == "Disease"]
    if len(diseases) < 2:
        return out

    # 并发症（正向）：原发病 + 并发/并发症 + 并发症
    for pat in COMP_FORWARD:
        pos = sent.find(pat)
        while pos != -1:
            heads = [d for d in diseases
                     if d["end"] <= pos and pos - d["end"] <= WIN_BEFORE
                     and _clean_bridge(sent[d["end"]:pos])]
            head = max(heads, key=lambda d: d["end"]) if heads else None
            tails = [d for d in diseases if d["start"] >= pos + len(pat) and d["start"] - (pos + len(pat)) <= WIN_AFTER]
            if head:
                for t in tails:
                    if head["standard_name"] != t["standard_name"]:
                        _add(head["standard_name"], "HAS_COMPLICATION", t["standard_name"], sent)
            pos = sent.find(pat, pos + len(pat))

    # 并发症（反向）：A 继发于 B ⇒ B 并发 A
    for pat in COMP_REVERSE:
        pos = sent.find(pat)
        while pos != -1:
            heads = [d for d in diseases
                     if d["end"] <= pos and pos - d["end"] <= WIN_BEFORE
                     and _clean_bridge(sent[d["end"]:pos])]
            head = max(heads, key=lambda d: d["end"]) if heads else None
            tails = [d for d in diseases if d["start"] >= pos + len(pat) and d["start"] - (pos + len(pat)) <= WIN_AFTER]
            if head:
                for t in tails:
                    if head["standard_name"] != t["standard_name"]:
                        _add(t["standard_name"], "HAS_COMPLICATION", head["standard_name"], sent)
            pos = sent.find(pat, pos + len(pat))

    # 相似易混：触发词前后窗口内的疾病两两配对
    for pat in SIM_PAT:
        pos = sent.find(pat)
        while pos != -1:
            near = [d for d in diseases if abs(d["start"] - pos) <= SIM_WIN or abs(d["end"] - pos) <= SIM_WIN]
            near = sorted(near, key=lambda d: d["start"])[:3]
            for i in range(len(near)):
                for j in range(i + 1, len(near)):
                    a, b = near[i], near[j]
                    if a["standard_name"] != b["standard_name"]:
                        _add(a["standard_name"], "SIMILAR_TO", b["standard_name"], sent)
            pos = sent.find(pat, pos + len(pat))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--min-support", type=int, default=1, help="至少被多少条语料支持才保留，用于压偶发噪声")
    args = ap.parse_args()

    from rule_ner import load_dict, rule_ner
    lex, ordered = load_dict()
    ner = lambda s: rule_ner(s, lex, ordered)  # noqa: E731

    all_pats = COMP_FORWARD + COMP_REVERSE + SIM_PAT
    seen = {}
    n = 0
    with open(QA, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            n += 1
            if args.limit and n > args.limit:
                break
            text = (row.get("answer") or "")
            if not text or not any(p in text for p in all_pats):
                continue
            qid = f"Q{n:05d}"
            for m in SENT_RE.finditer(text):
                sent = m.group(0)
                if not any(p in sent for p in all_pats):
                    continue
                for e in _extract_from_sentence(sent, ner, seen, qid):
                    e["source_question"] = row.get("question", "")[:120]
                    e["source_file"] = row.get("source_file", "")
            if n % 100000 == 0:
                print(f"  已扫 {n} 条，累计候选 {len(seen)}", flush=True)

    edges = sorted(seen.values(), key=lambda e: (-e["support"], e["head"]))
    kept = [e for e in edges if e["support"] >= args.min_support]

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["head", "rel", "tail", "evidence", "scope", "support", "qa_id", "source_question", "source_file"])
        w.writeheader()
        w.writerows(kept)

    comp = [e for e in kept if e["rel"] == "HAS_COMPLICATION"]
    sim = [e for e in kept if e["rel"] == "SIMILAR_TO"]
    print(f"\n扫描 {n} 条，候选边 {len(edges)}，support>={args.min_support} 保留 {len(kept)}"
          f"（HAS_COMPLICATION {len(comp)}，SIMILAR_TO {len(sim)}）")
    print(f"输出 → {OUT}")
    print("\nsupport 最高的 8 条：")
    for e in kept[:8]:
        print(f"  {e['head']} -{e['rel']}-> {e['tail']}  (x{e['support']}) | {e['evidence'][:50]}")


if __name__ == "__main__":
    main()
