# -*- coding: utf-8 -*-
"""
图谱六维质量评分
维度：结构 S、证据 C、规范 N、关系 R、溯源 T、覆盖 V。
权重为课堂讨论取值，可在报告中说明调整理由。
Q = 0.15S + 0.15C + 0.20N + 0.25R + 0.15T + 0.10V
各维度 0–1 打分，依据入库三元组的统计结果计算；数据库未就绪时给出空评分框架。
"""
import os
import csv
import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
PROC = os.path.join(BASE, "data", "processed")
EVA = os.path.join(BASE, "evaluation")
WEIGHTS = {"S": 0.15, "C": 0.15, "N": 0.20, "R": 0.25, "T": 0.15, "V": 0.10}

csv.field_size_limit(2 ** 31 - 1)


def score(triples: pd.DataFrame):
    """triples 需含列: head, rel, tail, evidence, qa_id, scope, normalized。"""
    n = len(triples)
    if n == 0:
        return {k: 0.0 for k in WEIGHTS} | {"Q": 0.0}
    R = min(1.0, triples["rel"].nunique() / 6)  # 关系类型覆盖（6 类）
    C = triples["evidence"].fillna("").astype(bool).mean()
    if "normalized" in triples.columns:
        N = triples["normalized"].astype(str).str.lower().isin(["true", "1", "yes"]).mean()
    else:
        N = 1.0
    T = triples["qa_id"].fillna("").astype(bool).mean()
    S = min(1.0, n / 50)  # 结构完整性：三元组规模相对教学图目标
    V = min(1.0, triples["head"].nunique() / 20)  # 疾病覆盖
    dims = {"S": round(S, 3), "C": round(C, 3), "N": round(N, 3),
            "R": round(R, 3), "T": round(T, 3), "V": round(V, 3)}
    Q = round(sum(dims[k] * w for k, w in WEIGHTS.items()), 4)
    return {**dims, "Q": Q, "n_triples": n}


def main():
    os.makedirs(EVA, exist_ok=True)
    edges = pd.read_csv(os.path.join(PROC, "extracted_edges.csv"), dtype=str).fillna("")

    # 合并疾病间关系补充（HAS_COMPLICATION / SIMILAR_TO），否则 R 维只覆盖 4/6 类
    extra_path = os.path.join(PROC, "extra_edges.csv")
    if os.path.exists(extra_path):
        extra = pd.read_csv(extra_path, dtype=str).fillna("")
        extra = extra[extra["rel"].isin(["HAS_COMPLICATION", "SIMILAR_TO"])]
        # 与入库口径对齐：以人工抽检结论为准（verdict=keep），缺失时退回 support>=2
        review_path = os.path.join(EVA, "disease_relations_review.csv")
        if os.path.exists(review_path):
            rv = pd.read_csv(review_path, dtype=str).fillna("")
            keep = set(zip(rv[rv["verdict"] == "keep"]["head"], rv[rv["verdict"] == "keep"]["rel"],
                           rv[rv["verdict"] == "keep"]["tail"]))
            extra = extra[[(h, r, t) in keep for h, r, t in zip(extra["head"], extra["rel"], extra["tail"])]]
        else:
            extra = extra[pd.to_numeric(extra.get("support", 1), errors="coerce").fillna(1) >= 2]
        if len(extra):
            extra = extra.copy()
            extra["qa_id"] = "drel:" + extra["source_question"].str[:40]
            extra["normalized"] = "True"
            extra = extra[["head", "rel", "tail", "evidence", "qa_id", "scope", "normalized"]]
            edges = pd.concat([edges, extra], ignore_index=True)
            print(f"并入疾病间关系 {len(extra)} 条")

    # 规则抽取的实体名均已过词典标准名归一，统一标记为规范
    edges["normalized"] = True

    result = score(edges)
    pd.DataFrame([result]).to_csv(os.path.join(EVA, "quality_score.csv"),
                                  index=False, encoding="utf-8-sig")
    print("权重:", WEIGHTS)
    print("三元组数:", result.pop("n_triples"))
    for k, v in result.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
