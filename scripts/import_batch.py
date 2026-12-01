# -*- coding: utf-8 -*-
"""
批量入库：把 batch_extract.py 产出的抽取结果写入 TuGraph。


输入：data/processed/extracted_nodes.csv、extracted_edges.csv
节点：读库内既有 id 判重，逐条 CREATE（单条失败不拖累其他）；关系：内存判重后逐条 MATCH-CREATE；证据截断到 200 字，避免超长属性写库失败；复用基础样例节点 id（同名不重复建）；兼容说明：本版本 MERGE / upsertVertex / UNWIND 存在 500/400 兼容问题，采用 CREATE。
"""
import os
import csv
import sys
import time

BASE = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(BASE, "scripts"))
from graph_db import TuGraphClient  # noqa: E402

csv.field_size_limit(2 ** 31 - 1)
PROC = os.path.join(BASE, "data", "processed")
REVIEW = "未经医学核验，仅供参考"
EVIDENCE_MAX = 200

DEMO_NODES = {
    ("Disease", "糖尿病"): "d1", ("Disease", "高血压"): "d2", ("Disease", "癫痫"): "d3",
    ("Symptom", "多饮"): "s1", ("Symptom", "多尿"): "s2", ("Symptom", "头晕"): "s3",
    ("Drug", "二甲双胍"): "g1", ("Examination", "头颅MR"): "e1", ("Department", "心内科"): "dep1",
}

REL_ENDPOINT = {
    "HAS_SYMPTOM": ("Disease", "Symptom"),
    "USES_DRUG": ("Disease", "Drug"),
    "BELONGS_TO": ("Disease", "Department"),
    "REQUIRES_EXAM": ("Disease", "Examination"),
    "HAS_COMPLICATION": ("Disease", "Disease"),
    "SIMILAR_TO": ("Disease", "Disease"),
}


def cypher_str(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace("'", "\\'")


def trunc(s: str) -> str:
    s = (s or "").strip()
    return s if len(s) <= EVIDENCE_MAX else s[:EVIDENCE_MAX] + "…"


def main():
    client = TuGraphClient()
    client.login()
    t0 = time.time()

    nodes = list(csv.DictReader(open(os.path.join(PROC, "extracted_nodes.csv"), encoding="utf-8-sig")))
    edges = list(csv.DictReader(open(os.path.join(PROC, "extracted_edges.csv"), encoding="utf-8-sig")))

    # 库内既有 id（含基础样例），避免唯一索引冲突
    existing = {r["id"] for r in client.run_cypher("MATCH (n) RETURN n.id AS id", ignore_error=True)}

    node_ids = dict(DEMO_NODES)
    n_add = n_fail = 0
    fail_samples = []
    for row in nodes:
        label, name = row["type"], row["standard_name"]
        key = (label, name)
        if key in node_ids:
            continue
        nid = f"{label[:3].lower()}_{name}"
        node_ids[key] = nid
        if nid in existing:
            continue
        aliases = row.get("aliases", "")
        desc = f"提及 {row.get('mention_count', '0')} 次"
        if aliases:
            desc += f"；别名：{aliases}"
        props = (f"id:'{cypher_str(nid)}', name:'{cypher_str(name)}', "
                 f"description:'{cypher_str(trunc(desc))}'")
        try:
            client.run_cypher(f"CREATE (n:{label} {{{props}}}) RETURN n.id AS id")
            existing.add(nid)
            n_add += 1
        except Exception as e:
            n_fail += 1
            if len(fail_samples) < 5:
                fail_samples.append((label, name, repr(e)[:80]))

    print(f"节点：新增 {n_add}，失败 {n_fail}，映射 {len(node_ids)}，耗时 {time.time()-t0:.1f}s")
    for s in fail_samples:
        print("  节点失败:", s)

    e_add = e_skip = e_drop = e_fail = 0
    seen_edges = set()
    edge_fail = []
    t1 = time.time()
    for idx, e in enumerate(edges):
        rel = e["rel"]
        if rel not in REL_ENDPOINT:
            e_drop += 1
            continue
        hl, tl = REL_ENDPOINT[rel]
        hid = node_ids.get((hl, e["head"]))
        tid = node_ids.get((tl, e["tail"]))
        if not hid or not tid:
            e_drop += 1
            continue
        ekey = (hid, rel, tid)
        if ekey in seen_edges:
            e_skip += 1
            continue
        seen_edges.add(ekey)
        evidence = trunc(f"[{e['source_field']}] {e['evidence']}")
        cypher = (
            f"MATCH (a:{hl} {{id:'{cypher_str(hid)}'}}), (b:{tl} {{id:'{cypher_str(tid)}'}}) "
            f"CREATE (a)-[r:{rel}]->(b) SET r.qa_id='{cypher_str(e['qa_id'])}', "
            f"r.evidence='{cypher_str(evidence)}', r.scope='{cypher_str(e['scope'])}', "
            f"r.review_status='{REVIEW}' RETURN type(r) AS rel"
        )
        try:
            client.run_cypher(cypher)
            e_add += 1
        except Exception:
            e_fail += 1
            if len(edge_fail) < 5:
                edge_fail.append((e["head"], rel, e["tail"]))
        if (idx + 1) % 2000 == 0:
            print(f"  关系进度 {idx+1}/{len(edges)}，耗时 {time.time()-t1:.1f}s")

    print(f"关系：新增 {e_add}，失败 {e_fail}，重复跳过 {e_skip}，端点缺失 {e_drop}，耗时 {time.time()-t1:.1f}s")
    for s in edge_fail:
        print("  关系失败:", s)

    nc = client.run_cypher("MATCH (n) RETURN count(n) AS cnt")[0]["cnt"]
    ec = client.run_cypher("MATCH ()-[r]->() RETURN count(r) AS cnt")[0]["cnt"]
    print(f"入库后图谱总览（库内实测）：节点 {nc}，关系 {ec}，总耗时 {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
