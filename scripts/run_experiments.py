# -*- coding: utf-8 -*-
"""
基线对比与消融实验
对比维度：
  - 基线：固定 Cypher / 模板匹配（不经过大模型）
  - Text2Cypher：大模型生成 + Schema 感知
  消融实验（逐一切换开关，观察指标变化）：
  - no_schema：Prompt 不注入图谱 Schema
  - no_evidence：不要求返回证据/溯源
  - no_guard：关闭只读安全校验（仅用于对照，不实际执行写语句）

指标：可回答率、Cypher 合法率、答案命中率；不可回答样本另统计正确拒答率。
baseline 变体走真实模板基线；text2cypher 与消融变体走大模型链路。
逐条明细写入 evaluation/detail_<variant>.csv，供错误分析引用。
"""
import os
import csv
import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
EVA = os.path.join(BASE, "evaluation")

_client = None

# 消融开关映射
LLM_SWITCHES = {
    "text2cypher": dict(use_schema=True, use_evidence=True, use_guard=True),
    "no_schema": dict(use_schema=False, use_evidence=True, use_guard=True),
    "no_evidence": dict(use_schema=True, use_evidence=False, use_guard=True),
    "no_guard": dict(use_schema=True, use_evidence=True, use_guard=False),
}


def _get_client():
    global _client
    if _client is None:
        from graph_db import TuGraphClient
        _client = TuGraphClient()
        _client.login()
    return _client


def load_test_set():
    return pd.read_csv(os.path.join(EVA, "test_set.csv"), dtype=str).fillna("")


def evaluate_answer(expected: str, predicted: list):
    """标准答案用分号分隔，计算命中率；不可回答样本返回 None。"""
    if not expected:
        return None
    gold = [x for x in expected.split(";") if x]
    pred_text = " ".join(str(p) for p in predicted)
    hit = sum(1 for g in gold if g and g in pred_text)
    return round(hit / len(gold), 4) if gold else 0.0


def _pred_text(answers: list):
    pred = []
    for a in answers:
        pred += [str(v) for v in a.values() if isinstance(v, str) and v]
    return pred


def _run_baseline(test_set: pd.DataFrame):
    """真实模板基线：逐条提问，统计 Cypher 合法率与答案命中率。"""
    client = _get_client()
    cypher_ok = 0
    hit_sum = 0.0
    hit_n = 0
    answerable = 0
    refused = 0
    detail = []
    for _, row in test_set.iterrows():
        r = baseline_ask(row["question"], client)
        hit = evaluate_answer(row["expected_answer"], _pred_text(r["answers"]))
        if row["answerable"] == "1":
            answerable += 1
            if r["valid"] and r["cypher"]:
                cypher_ok += 1
            if hit is not None:
                hit_sum += hit
                hit_n += 1
        else:
            if not r["answers"]:
                refused += 1
        detail.append({
            "qid": row["qid"], "question": row["question"], "variant": "baseline",
            "cypher": r["cypher"] or "", "valid": r["valid"],
            "n_answers": len(r["answers"]), "hit": hit if hit is not None else "",
            "message": r["message"],
        })
    cypher_valid = round(cypher_ok / answerable, 4) if answerable else 0.0
    answer_hit = round(hit_sum / hit_n, 4) if hit_n else 0.0
    _write_detail("baseline", detail)
    return {
        "variant": "baseline",
        "total": len(test_set),
        "answerable": answerable,
        "cypher_valid": cypher_valid,
        "answer_hit": answer_hit,
        "refuse_correct": round(refused / (len(test_set) - answerable), 4) if (len(test_set) - answerable) else 0.0,
        "note": "模板基线真实跑测试集；答案命中含规则误挂噪声",
    }


def baseline_ask(question: str, client):
    from baseline_qa import ask
    return ask(question, client)


def _run_llm_variant(variant: str, test_set: pd.DataFrame):
    """大模型 Text2Cypher / 消融变体：逐条调用，统计合法率、命中率、拒答正确率。"""
    from text2cypher import answer
    client = _get_client()
    switches = LLM_SWITCHES[variant]
    cypher_ok = 0
    hit_sum = 0.0
    hit_n = 0
    answerable = 0
    refused = 0
    detail = []
    for _, row in test_set.iterrows():
        try:
            r = answer(row["question"], client, **switches)
        except Exception as e:
            r = {"answers": [], "cypher": None, "valid": False, "message": f"异常: {e}"}
        hit = evaluate_answer(row["expected_answer"], _pred_text(r["answers"]))
        if row["answerable"] == "1":
            answerable += 1
            if r["valid"] and r["cypher"]:
                cypher_ok += 1
            if hit is not None:
                hit_sum += hit
                hit_n += 1
        else:
            if not r["answers"]:
                refused += 1
        detail.append({
            "qid": row["qid"], "question": row["question"], "variant": variant,
            "cypher": r["cypher"] or "", "valid": r["valid"],
            "n_answers": len(r["answers"]), "hit": hit if hit is not None else "",
            "message": r["message"],
        })
    cypher_valid = round(cypher_ok / answerable, 4) if answerable else 0.0
    answer_hit = round(hit_sum / hit_n, 4) if hit_n else 0.0
    refuse_total = len(test_set) - answerable
    refuse_correct = round(refused / refuse_total, 4) if refuse_total else 0.0
    _write_detail(variant, detail)
    return {
        "variant": variant,
        "total": len(test_set),
        "answerable": answerable,
        "cypher_valid": cypher_valid,
        "answer_hit": answer_hit,
        "refuse_correct": refuse_correct,
        "note": f"大模型链路（开关: {switches}）真实跑测试集",
    }


def _write_detail(variant: str, detail: list):
    if not detail:
        return
    path = os.path.join(EVA, f"detail_{variant}.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(detail[0].keys()))
        writer.writeheader()
        writer.writerows(detail)


def run_variant(variant: str, test_set: pd.DataFrame):
    total = len(test_set)
    answerable = int((test_set["answerable"] == "1").sum())
    if variant == "baseline":
        return _run_baseline(test_set)
    if variant in LLM_SWITCHES:
        return _run_llm_variant(variant, test_set)
    return {
        "variant": variant, "total": total, "answerable": answerable,
        "cypher_valid": 0, "answer_hit": 0.0, "refuse_correct": 0.0,
        "note": "未知变体",
    }


def main():
    test_set = load_test_set()
    variants = ["baseline", "text2cypher", "no_schema", "no_evidence", "no_guard"]
    rows = [run_variant(v, test_set) for v in variants]
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(EVA, "experiment_results.csv"), index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
