# -*- coding: utf-8 -*-
"""
规则法 / 大模型法 在 40 条金标准上的 NER 与 RE 评测

匹配键：实体 (standard_name, type)，关系 (head, rel, tail)；总体指标按 micro 汇总后计算。
金标准：data/annotation/annotation_gold.csv（make_gold.py 产出）；规则法预测：现场跑 rule_ner + rule_re（与 batch_extract 同口径）；大模型法预测：直接复用 annotation_draft.csv 的 llm_entities / llm_relations（已抽样跑过，无需重调模型）。
"""
import os
import sys
import csv
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ANN = os.path.join(BASE, "data", "annotation")
EVA = os.path.join(BASE, "evaluation")
GOLD = os.path.join(ANN, "annotation_gold.csv")
DRAFT = os.path.join(ANN, "annotation_draft.csv")
TEMPLATE = os.path.join(ANN, "annotation_template.csv")

csv.field_size_limit(2 ** 31 - 1)

REL_MAP = {"RECOMMENDS_EXAM": "REQUIRES_EXAM"}


def ent_key(e):
    return (e.get("standard_name") or e.get("text"), e.get("type"))


def norm_name(name, lex):
    """别名/原词统一映射到词典标准名，保证金标准与两法在同一口径下比较。"""
    if not name:
        return name
    hit = lex.get(name)
    return hit[0] if hit else name


def rel_key(r, lex=None):
    h, t = r.get("head"), r.get("tail")
    if lex is not None:
        h, t = norm_name(h, lex), norm_name(t, lex)
    return (h, r.get("rel"), t)


def prf(tp, fp, fn):
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return round(p, 4), round(r, 4), round(f, 4)


def load_gold():
    g = {}
    for r in csv.DictReader(open(GOLD, encoding="utf-8-sig")):
        g[r["qa_id"]] = {
            "entities": json.loads(r["entities"] or "[]"),
            "relations": json.loads(r["relations"] or "[]"),
        }
    return g


def load_draft():
    return {r["qa_id"]: r for r in csv.DictReader(open(DRAFT, encoding="utf-8-sig"))}


def rule_predict(text, question, lex, ordered):
    from rule_ner import rule_ner
    from rule_re import rule_re
    mentions = rule_ner(text, lex, ordered)
    ents = [{"standard_name": m["standard_name"], "text": m["text"], "type": m["type"]} for m in mentions]
    rels = []
    for r in rule_re(text, mentions, question):
        row = dict(r)
        row["rel"] = REL_MAP.get(row["rel"], row["rel"])
        rels.append(row)
    return ents, rels


def llm_predict(draft_row):
    """复用预标注里已落盘的大模型结果（人读字符串）。"""
    import re
    from make_gold import parse_entities, parse_relations
    return parse_entities(draft_row.get("llm_entities", "")), parse_relations(draft_row.get("llm_relations", ""))


def main():
    if not os.path.exists(GOLD):
        print(f"缺少金标准：{GOLD}\n请先运行 make_gold.py")
        return

    gold = load_gold()
    draft = load_draft()
    tpl = {r["qa_id"]: r for r in csv.DictReader(open(TEMPLATE, encoding="utf-8-sig"))}

    from rule_ner import load_dict
    lex, ordered = load_dict()

    metrics, errors = [], []
    for method in ("rule", "llm"):
        agg_e = {"TP": 0, "FP": 0, "FN": 0}
        agg_r = {"TP": 0, "FP": 0, "FN": 0}
        for qid, g in gold.items():
            row = tpl.get(qid, {})
            if method == "rule":
                text = (row.get("question") or "") + "\n" + (row.get("answer") or "")[:800]
                p_ents, p_rels = rule_predict(text, row.get("question", ""), lex, ordered)
            else:
                p_ents, p_rels = llm_predict(draft.get(qid, {}))

            g_e = {(norm_name(ent_key(x)[0], lex), ent_key(x)[1]) for x in g["entities"]}
            p_e = {(norm_name(ent_key(x)[0], lex), ent_key(x)[1]) for x in p_ents}
            g_r = {rel_key(x, lex) for x in g["relations"]}
            p_r = {rel_key(x, lex) for x in p_rels}

            agg_e["TP"] += len(g_e & p_e)
            agg_e["FP"] += len(p_e - g_e)
            agg_e["FN"] += len(g_e - p_e)
            agg_r["TP"] += len(g_r & p_r)
            agg_r["FP"] += len(p_r - g_r)
            agg_r["FN"] += len(g_r - p_r)

            for miss in sorted(g_e - p_e):
                errors.append({"method": method, "qa_id": qid, "task": "NER", "error": "FN(漏抽)", "item": f"{miss[0]}({miss[1]})"})
            for wrong in sorted(p_e - g_e):
                errors.append({"method": method, "qa_id": qid, "task": "NER", "error": "FP(误抽)", "item": f"{wrong[0]}({wrong[1]})"})
            for miss in sorted(g_r - p_r):
                errors.append({"method": method, "qa_id": qid, "task": "RE", "error": "FN(漏抽)", "item": f"{miss[0]}-{miss[1]}->{miss[2]}"})
            for wrong in sorted(p_r - g_r):
                errors.append({"method": method, "qa_id": qid, "task": "RE", "error": "FP(误抽)", "item": f"{wrong[0]}-{wrong[1]}->{wrong[2]}"})

        for task, agg in (("NER", agg_e), ("RE", agg_r)):
            p, r, f = prf(agg["TP"], agg["FP"], agg["FN"])
            metrics.append({"method": method, "task": task, "TP": agg["TP"], "FP": agg["FP"],
                            "FN": agg["FN"], "P": p, "R": r, "F1": f})

    ner_rows = [m for m in metrics if m["task"] == "NER"]
    re_rows = [m for m in metrics if m["task"] == "RE"]
    for name, rows in (("ner_metrics.csv", ner_rows), ("re_metrics.csv", re_rows)):
        with open(os.path.join(EVA, name), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["method", "task", "TP", "FP", "FN", "P", "R", "F1"])
            w.writeheader()
            w.writerows(rows)
    with open(os.path.join(EVA, "evaluation_errors.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["method", "qa_id", "task", "error", "item"])
        w.writeheader()
        w.writerows(errors)

    print(f"金标准 {len(gold)} 条\n")
    print(f"{'方法':<8}{'任务':<6}{'TP':>5}{'FP':>5}{'FN':>5}{'P':>8}{'R':>8}{'F1':>8}")
    for m in metrics:
        print(f"{m['method']:<8}{m['task']:<6}{m['TP']:>5}{m['FP']:>5}{m['FN']:>5}"
              f"{m['P']:>8.3f}{m['R']:>8.3f}{m['F1']:>8.3f}")
    print(f"\n错误明细 {len(errors)} 行 → evaluation/evaluation_errors.csv")


if __name__ == "__main__":
    main()
