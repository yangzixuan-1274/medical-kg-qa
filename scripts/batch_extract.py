# -*- coding: utf-8 -*-
"""
批量规则抽取：在清洗后的抽样 QA 上跑规则 NER/RE，输出归一去重后的三元组。

输出：
  data/processed/extracted_nodes.csv  实体（type, standard_name, aliases, source_qids, mention_count）
  data/processed/extracted_edges.csv  关系（head, rel, tail, evidence, scope, qa_id, source_field）

说明：
  - 实体按 (type, standard_name) 归一；别名集合合并；
  - 关系按 (head, rel, tail) 去重，保留首条证据与 qa_id；
  - Department 直接由问答的标准科室字段建节点；
  - 仅做规则抽取，不写库；入库由 import_batch.py 完成。
"""
import os
import csv
import sys
import collections

BASE = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(BASE, "scripts"))
from rule_ner import load_dict, rule_ner  # noqa: E402
from rule_re import rule_re  # noqa: E402

PROC = os.path.join(BASE, "data", "processed")
REVIEW = "未经医学核验，仅供参考"

# 规则 RE 的关系名与 Schema 边标签对齐（RECOMMENDS_EXAM 统一为 REQUIRES_EXAM）
REL_MAP = {"RECOMMENDS_EXAM": "REQUIRES_EXAM"}


def main():
    lex, ordered = load_dict()
    rows = list(csv.DictReader(open(os.path.join(PROC, "qa_clean.csv"), encoding="utf-8-sig")))

    nodes = {}  # (type, name) -> {aliases:set, qids:set, count}
    edges = {}  # (head, rel, tail) -> edge dict

    for idx, r in enumerate(rows):
        qid = f"Q{idx + 1:05d}"
        question = r["question"]
        answer = r["answer"]
        dept = r["department"]
        text = question + " " + answer

        mentions = rule_ner(text, lex, ordered)
        for m in mentions:
            key = (m["type"], m["standard_name"])
            node = nodes.setdefault(key, {"aliases": set(), "qids": set(), "count": 0})
            node["aliases"].add(m["text"])
            node["qids"].add(qid)
            node["count"] += 1

        # 科室节点：标准科室直接入 Department
        if dept:
            key = ("Department", dept)
            node = nodes.setdefault(key, {"aliases": set(), "qids": set(), "count": 0})
            node["qids"].add(qid)
            node["count"] += 1

        relations = rule_re(text, mentions, question=question)
        for rel in relations:
            rel_name = REL_MAP.get(rel["rel"], rel["rel"])
            head, tail = rel["head"], rel["tail"]
            # 问答自带科室只作为来源字段，不据此给疾病建 BELONGS_TO，避免张冠李戴；
            # BELONGS_TO 仅在规则 RE 识别到明确科室意图（如「属于/挂哪个科」）时生成。
            ekey = (head, rel_name, tail)
            if ekey not in edges:
                edges[ekey] = {
                    "head": head, "rel": rel_name, "tail": tail,
                    "evidence": rel["evidence"], "scope": rel["scope"],
                    "qa_id": qid, "source_field": "answer",
                }

    # 写节点
    with open(os.path.join(PROC, "extracted_nodes.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["type", "standard_name", "aliases", "source_qids", "mention_count"])
        for (typ, name), n in sorted(nodes.items()):
            w.writerow([typ, name, "|".join(sorted(a for a in n["aliases"] if a)),
                        "|".join(sorted(n["qids"])), n["count"]])

    # 写关系
    with open(os.path.join(PROC, "extracted_edges.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["head", "rel", "tail", "evidence", "scope", "qa_id", "source_field"])
        for e in sorted(edges.values(), key=lambda x: (x["rel"], x["head"], x["tail"])):
            w.writerow([e["head"], e["rel"], e["tail"], e["evidence"], e["scope"],
                        e["qa_id"], e["source_field"]])

    type_count = collections.Counter(t for t, _ in nodes)
    rel_count = collections.Counter(e["rel"] for e in edges.values())
    print(f"QA 条数: {len(rows)}")
    print(f"抽取实体: {len(nodes)}  关系: {len(edges)}")
    print("实体类型分布:", dict(type_count))
    print("关系类型分布:", dict(rel_count))


if __name__ == "__main__":
    main()
