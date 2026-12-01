# -*- coding: utf-8 -*-
"""
把疾病间关系（HAS_COMPLICATION / SIMILAR_TO）补进 TuGraph

用法：
  python import_extra_edges.py --dry-run   # 只统计，不写库
  python import_extra_edges.py             # 实际入库
端点按库内既有 Disease 节点 id 匹配，缺失则跳过并计数；边属性只写 Schema 允许的 qa_id/evidence/scope/review_status（写未建模属性会 500）。
"""
import os
import sys
import csv
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_db import TuGraphClient

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXTRA = os.path.join(BASE, "data", "processed", "extra_edges.csv")

csv.field_size_limit(2 ** 31 - 1)

REL_LABELS = {"HAS_COMPLICATION", "SIMILAR_TO"}
REVIEW = "auto"
MAX_EVIDENCE = 200


def cypher_str(s):
    """转义单引号与反斜杠，避免 Cypher 语法错误。"""
    if s is None:
        return ""
    return str(s).replace("\\", "\\\\").replace("'", "\\'")


def trunc(s, n=MAX_EVIDENCE):
    s = (s or "").replace("\n", " ").strip()
    return s[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-support", type=int, default=1)
    args = ap.parse_args()

    rows = list(csv.DictReader(open(EXTRA, encoding="utf-8-sig")))
    before = len(rows)
    if args.min_support > 1:
        rows = [r for r in rows if int(r.get("support") or 1) >= args.min_support]
        print(f"读入候选边 {before} 条，按 support>={args.min_support} 保留 {len(rows)} 条")
    else:
        print(f"读入候选边 {len(rows)} 条")

    client = TuGraphClient()
    client.login()

    node_ids = {r["id"] for r in client.run_cypher("MATCH (n) RETURN n.id AS id", ignore_error=True) if r.get("id")}
    print(f"库内节点 {len(node_ids)}")

    # 按名称建映射：库内既有演示节点用短 id（d1/d2/d3），不能按 dis_名称 硬拼
    name2id = {}
    for r in client.run_cypher("MATCH (n:Disease) RETURN n.id AS id, n.name AS name", ignore_error=True):
        if r.get("name") and r.get("id"):
            name2id.setdefault(r["name"], r["id"])
    print(f"库内疾病节点 {len(name2id)}")

    existing = set()
    for r in client.run_cypher("MATCH (a)-[e]->(b) RETURN a.id AS a, type(e) AS rel, b.id AS b", ignore_error=True):
        if r.get("rel") in REL_LABELS:
            existing.add((r.get("a"), r.get("rel"), r.get("b")))
    print(f"库内既有疾病间关系 {len(existing)} 条")

    add = skip = drop = fail = 0
    fails = []
    t0 = time.time()
    for i, row in enumerate(rows, 1):
        rel = row["rel"]
        if rel not in REL_LABELS:
            drop += 1
            continue
        hid = name2id.get(row["head"])
        tid = name2id.get(row["tail"])
        if not hid or not tid:
            drop += 1
            continue
        key = (hid, rel, tid)
        if key in existing:
            skip += 1
            continue
        existing.add(key)

        if args.dry_run:
            add += 1
            continue

        evidence = trunc(row.get("evidence", ""))
        cypher = (
            f"MATCH (a:Disease {{id:'{cypher_str(hid)}'}}), (b:Disease {{id:'{cypher_str(tid)}'}}) "
            f"CREATE (a)-[r:{rel}]->(b) SET r.evidence='{cypher_str(evidence)}', "
            f"r.scope='{cypher_str(row.get('scope') or 'general')}', "
            f"r.review_status='{REVIEW}' RETURN type(r) AS rel"
        )
        try:
            client.run_cypher(cypher)
            add += 1
        except Exception as e:
            fail += 1
            if len(fails) < 5:
                fails.append((row["head"], rel, row["tail"], repr(e)[:80]))

    tag = "（干跑，未写库）" if args.dry_run else ""
    print(f"新增 {add}，重复跳过 {skip}，端点缺失 {drop}，失败 {fail}，耗时 {time.time()-t0:.1f}s {tag}")
    for f in fails:
        print("  失败:", f)

    if not args.dry_run:
        for rel in sorted(REL_LABELS):
            c = client.run_cypher(f"MATCH ()-[r:{rel}]->() RETURN count(r) AS c")[0]["c"]
            print(f"  库内 {rel}: {c}")
        nc = client.run_cypher("MATCH (n) RETURN count(n) AS c")[0]["c"]
        ec = client.run_cypher("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"]
        print(f"图谱总览：节点 {nc}，关系 {ec}")


if __name__ == "__main__":
    main()
