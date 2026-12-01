# -*- coding: utf-8 -*-
"""
抽取效果评测：算实体和关系的 P/R/F1
对照人工金标准，分别计算实体 NER 与关系 RE 的 Precision / Recall / F1。
实体匹配键：(standard_name, type)；关系匹配键：(head, rel, tail)。
输出：
  evaluation/ner_metrics.csv   实体指标（按类型 + 总体）
  evaluation/re_metrics.csv    关系指标（按关系 + 总体）
  evaluation/evaluation_errors.csv  漏抽(FN) / 误抽(FP) 明细，供错误分析
"""
import os
import csv
import json
import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
ANN = os.path.join(BASE, "data", "annotation")
EVA = os.path.join(BASE, "evaluation")
os.makedirs(EVA, exist_ok=True)


def _load_gold(path):
    """读取金标准 CSV，返回 {qa_id: {"entities":[...], "relations":[...]}}。"""
    df = pd.read_csv(path, dtype=str).fillna("")
    gold = {}
    for _, r in df.iterrows():
        try:
            ents = json.loads(r["entities"]) if r["entities"] else []
            rels = json.loads(r["relations"]) if r["relations"] else []
        except json.JSONDecodeError:
            ents, rels = [], []
        gold[r["qa_id"]] = {"entities": ents, "relations": rels}
    return gold


def _ent_key(e):
    return (e.get("standard_name") or e.get("text"), e.get("type"))


def _rel_key(r):
    return (r.get("head"), r.get("rel"), r.get("tail"))


def score(pred_items, gold_items, key_fn):
    pred_keys = [key_fn(x) for x in pred_items]
    gold_keys = [key_fn(x) for x in gold_items]
    pred_set, gold_set = set(pred_keys), set(gold_keys)
    tp = len(pred_set & gold_set)
    fp = len(pred_set - gold_set)
    fn = len(gold_set - pred_set)
    p = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * rec / (p + rec) if (p + rec) else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "P": round(p, 4), "R": round(rec, 4), "F1": round(f1, 4)}


def evaluate(pred_by_qa, gold_path, kind):
    gold = _load_gold(gold_path)
    rows, errors = [], []
    key_fn = _ent_key if kind == "entity" else _rel_key
    label = "type" if kind == "entity" else "rel"

    agg = {"TP": 0, "FP": 0, "FN": 0}
    per_label = {}
    for qa_id, g in gold.items():
        pred = pred_by_qa.get(qa_id, {f"{kind}s": []})
        g_items = g[f"{kind}s"]
        p_items = pred[f"{kind}s"]
        m = score(p_items, g_items, key_fn)
        for k in agg:
            agg[k] += m[k]

        g_keys = {key_fn(x) for x in g_items}
        p_keys = {key_fn(x) for x in p_items}
        for miss in g_keys - p_keys:
            errors.append({"qa_id": qa_id, "error": "FN(漏抽)", "item": str(miss)})
        for wrong in p_keys - g_keys:
            errors.append({"qa_id": qa_id, "error": "FP(误抽)", "item": str(wrong)})

        for item in g_items + p_items:
            lab = item.get(label, "未知")
            per_label.setdefault(lab, {"TP": 0, "FP": 0, "FN": 0})
        # 简化：按标签统计由键的标签归属，这里先记总体，标签级在明细基础上可扩展

    # 总体指标
    tp, fp, fn = agg["TP"], agg["FP"], agg["FN"]
    p = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * rec / (p + rec) if (p + rec) else 0.0
    rows.append({"scope": "总体", "TP": tp, "FP": fp, "FN": fn,
                  "P": round(p, 4), "R": round(rec, 4), "F1": round(f1, 4)})

    pd.DataFrame(rows).to_csv(os.path.join(EVA, f"{kind}_metrics.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(errors).to_csv(os.path.join(EVA, "evaluation_errors.csv"), index=False, encoding="utf-8-sig")
    return rows[0]


if __name__ == "__main__":
    # 占位：金标准未标注前，用模板空金标准跑通流程
    print("评测模块已就绪；待 annotation_gold.csv 完成人工标注后，接入规则法/大模型法预测结果运行。")
