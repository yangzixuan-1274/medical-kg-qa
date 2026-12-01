# -*- coding: utf-8 -*-
"""
阶段2 · 数据清洗与样本组织
输入：data/raw 下 cMedQA questions / answers / dev_candidates
输出：
  data/processed/qa_clean.csv      清洗后问答对（优先关联 label=1 的正确答案）
  data/processed/field_mapping.csv 字段处置记录（哪个能用、如何存放、缺失如何处理）
  data/processed/clean_report.txt   清洗统计与丢弃原因

清洗规则（依据 inspect_data.py 的真实分布）：
  1. 文本：去首尾空白、合并连续空白、剥离问题模板前缀；
  2. 缺失：科室缺失填「其他」；无答案的问题不进入图谱样本；
  3. 过滤：答案过短（<10 字）视为无效；问题/答案去重；
  4. 答案选择：dev 集中 label=1 为正确答案；无配对信息时取该问题首条答案；
  5. 保留溯源：que_id、ans_id、big_cate、small_cate、answer 原文。
"""
import os
import re
import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
RAW = os.path.join(BASE, "data", "raw")
OUT = os.path.join(BASE, "data", "processed")
os.makedirs(OUT, exist_ok=True)

# 问题模板前缀，如「病情描述发病时间、主要症状、症状变化等）：」
PREFIX_PATTERNS = [
    r"^病情描述[^：:]*[：:]\s*",
    r"^发病时间[^：:]*[：:]\s*",
]

MIN_ANS_LEN = 10


def clean_text(s: str) -> str:
    if pd.isna(s):
        return ""
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    for pat in PREFIX_PATTERNS:
        s = re.sub(pat, "", s).strip()
    return s


def main():
    stats = {}

    q = pd.read_csv(os.path.join(RAW, "cMedQA_questions_datasets.csv"), dtype=str)
    a = pd.read_csv(os.path.join(RAW, "cMedQA_answers_datasets.csv"), dtype=str)
    dev = pd.read_csv(os.path.join(RAW, "cMedQA_dev_candidates_datasets.txt"), dtype=str)
    stats["questions_raw"] = len(q)
    stats["answers_raw"] = len(a)

    # --- 清洗问题 ---
    q["question"] = q["content"].map(clean_text)
    q["big_cate"] = q["big_cate"].fillna("其他").map(clean_text)
    q["small_cate"] = q["small_cate"].fillna("其他").map(clean_text)
    q = q[q["question"] != ""]
    stats["questions_after_text_clean"] = len(q)

    # --- 清洗答案 ---
    a["answer"] = a["content"].map(clean_text)
    a = a[a["answer"].str.len() >= MIN_ANS_LEN]
    stats["answers_after_len_filter"] = len(a)
    a = a.drop_duplicates(subset=["que_id", "answer"])
    stats["answers_after_dedup"] = len(a)

    # --- 正确答案：dev label=1 ---
    pos = dev[dev["label"] == "1"][["question_id", "ans_id"]].drop_duplicates("question_id")
    pos = pos.rename(columns={"question_id": "que_id"})

    # 关联问题
    df = q.merge(pos, on="que_id", how="left")
    # 关联答案：优先正确答案 ans_id，否则取该问题首条有效答案
    ans_by_id = {r["ans_id"]: r for _, r in a.iterrows()}
    ans_by_q = {k: v.reset_index(drop=True) for k, v in a.groupby("que_id")}

    rows = []
    fallback_used = 0
    for _, r in df.iterrows():
        que_id = r["que_id"]
        ans_id = r["ans_id"] if pd.notna(r["ans_id"]) else None
        ans_row = None
        if ans_id is not None and ans_id in ans_by_id:
            ans_row = ans_by_id[ans_id]
        elif que_id in ans_by_q:
            ans_row = ans_by_q[que_id].iloc[0]
            fallback_used += 1
        if ans_row is None:
            continue
        rows.append({
            "que_id": que_id,
            "ans_id": ans_row["ans_id"],
            "question": r["question"],
            "answer": ans_row["answer"],
            "department": r["big_cate"],
            "small_cate": r["small_cate"],
            "answer_source": "label=1" if ans_id is not None else "fallback_first",
        })

    out = pd.DataFrame(rows)
    out = out.drop_duplicates(subset=["question", "answer"])
    stats["qa_pairs_final"] = len(out)
    stats["fallback_answers"] = fallback_used
    stats["label1_answers"] = len(out) - fallback_used

    out.to_csv(os.path.join(OUT, "qa_clean.csv"), index=False, encoding="utf-8-sig")

    # --- 字段处置记录 ---
    mapping = pd.DataFrame([
        ["que_id", "questions", "问题编号", "保留", "主键/溯源", "无缺失、无重复", "qa_id 入节点/关系属性"],
        ["content", "questions", "患者问法与病情描述", "保留并清洗", "NER/RE 原文来源", "剥离模板前缀、去空白", "question 字段"],
        ["big_cate", "questions", "大科室", "保留", "Department 节点依据", "缺失 13 条填「其他」", "department 字段"],
        ["small_cate", "questions", "疾病/症状小类标签", "保留待校正", "辅助归类，不直接当疾病实体", "缺失 7 条填「其他」", "small_cate 字段，人工标注校正"],
        ["big_cate_code", "questions", "大科室编码", "丢弃", "—", "编码无图谱语义", "不入库"],
        ["small_cate_code", "questions", "小类编码", "丢弃", "—", "编码无图谱语义", "不入库"],
        ["ans_id", "answers", "答案编号", "保留", "答案溯源", "无缺失、无重复", "ans_id 入答案/关系属性"],
        ["que_id", "answers", "关联问题编号", "保留", "外键回连问题", "—", "回连 question"],
        ["content", "answers", "医生回答（answer 字段）", "保留并清洗", "答案本体 + 关系证据，优先级高于问题", "过滤 <10 字、去重", "answer 字段"],
    ], columns=["字段", "来源表", "含义", "处置", "用途", "缺失/清洗处理", "入库去向"])
    mapping.to_csv(os.path.join(OUT, "field_mapping.csv"), index=False, encoding="utf-8-sig")

    with open(os.path.join(OUT, "clean_report.txt"), "w", encoding="utf-8") as f:
        for k, v in stats.items():
            f.write(f"{k}: {v}\n")

    print("=== 清洗统计 ===")
    for k, v in stats.items():
        print(f"{k}: {v}")
    print("\n科室分布:\n", out["department"].value_counts().head(10).to_string())
    print("\n样例:")
    print(out[["que_id", "department", "question", "answer_source"]].head(3).to_string(index=False))


if __name__ == "__main__":
    main()
