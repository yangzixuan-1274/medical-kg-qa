# -*- coding: utf-8 -*-
"""
重建疾病间关系（补齐 qa_id 溯源）：
1) 清空库内 HAS_COMPLICATION / SIMILAR_TO 全部边（仅这 115 条，可由 CSV 完整重建）
2) 按 extra_edges.csv（support>=2）重新导入，写入 qa_id / evidence / scope / review_status
3) 导出全量到 evaluation/disease_relations_review.csv
4) 依据人工抽检清单（prune_disease_relations.DROP）删除错误边，并回写 verdict

用法：
  python rebuild_disease_relations.py --dry-run
  python rebuild_disease_relations.py
"""
import os
import sys
import csv
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_db import TuGraphClient
from prune_disease_relations import DROP

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXTRA = os.path.join(BASE, "data", "processed", "extra_edges.csv")
REVIEW = os.path.join(BASE, "evaluation", "disease_relations_review.csv")

csv.field_size_limit(2 ** 31 - 1)
RELS = ("HAS_COMPLICATION", "SIMILAR_TO")
DROP_SET = set(DROP)
WHITE = ("\\", "'")


def cs(s):
    """Cypher 字符串转义。"""
    s = "" if s is None else str(s)
    return s.replace("\\", "\\\\").replace("'", "\\'")


def trunc(s, n=200):
    return (s or "").replace("\n", " ").strip()[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [r for r in csv.DictReader(open(EXTRA, encoding="utf-8-sig"))
            if r["rel"] in RELS and int(r.get("support") or 1) >= 2]
    print(f"候选边（support>=2）：{len(rows)}")

    client = TuGraphClient()
    client.login()
    name2id = {}
    for r in client.run_cypher("MATCH (n:Disease) RETURN n.id AS id, n.name AS name", ignore_error=True):
        if r.get("name") and r.get("id"):
            name2id.setdefault(r["name"], r["id"])

    if not args.dry_run:
        for rel in RELS:
            c = client.run_cypher(f"MATCH ()-[r:{rel}]->() RETURN count(r) AS c")[0]["c"]
            client.run_cypher(f"MATCH ()-[r:{rel}]->() DELETE r")
            print(f"清空 {rel}: {c} 条")

    added = drop_endpoint = fail = 0
    for row in rows:
        hid = name2id.get(row["head"])
        tid = name2id.get(row["tail"])
        if not hid or not tid:
            drop_endpoint += 1
            continue
        if args.dry_run:
            added += 1
            continue
        q = (f"MATCH (a:Disease {{id:'{cs(hid)}'}}), (b:Disease {{id:'{cs(tid)}'}}) "
             f"CREATE (a)-[r:{row['rel']}]->(b) "
             f"SET r.qa_id='{cs(row.get('qa_id'))}', r.evidence='{cs(trunc(row.get('evidence')))}', "
             f"r.scope='general', r.review_status='auto'")
        try:
            client.run_cypher(q)
            added += 1
        except Exception as e:
            fail += 1
            if fail <= 3:
                print("  写入失败:", row["head"], row["rel"], row["tail"], repr(e)[:70])

    print(f"导入 {added} 条，端点缺失 {drop_endpoint}，失败 {fail}"
          f"{'（干跑，未写库）' if args.dry_run else ''}")
    if args.dry_run:
        return

    # 3) 导出全量
    out = []
    for rel in RELS:
        q = (f"MATCH (a:Disease)-[r:{rel}]->(b:Disease) "
             f"RETURN a.name AS head, b.name AS tail, COALESCE(r.evidence,'') AS evidence, "
             f"COALESCE(r.qa_id,'') AS qa_id ORDER BY a.name")
        for r in client.run_cypher(q, ignore_error=True):
            out.append({"rel": rel, "head": r.get("head"), "tail": r.get("tail"),
                        "evidence": r.get("evidence", ""), "qa_id": r.get("qa_id", ""),
                        "verdict": "drop" if (rel, r.get("head"), r.get("tail")) in DROP_SET else "keep"})
    with open(REVIEW, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["rel", "head", "tail", "evidence", "qa_id", "verdict"])
        w.writeheader()
        w.writerows(out)
    print(f"导出抽检表 {len(out)} 行 → {REVIEW}")

    # 4) 删除抽检判为错误的边
    deleted = miss = 0
    for rel, head, tail in DROP:
        cnt = client.run_cypher(
            f"MATCH (a:Disease {{name:'{cs(head)}'}})-[r:{rel}]->(b:Disease {{name:'{cs(tail)}'}}) "
            f"RETURN count(r) AS c")[0]["c"]
        if not cnt:
            miss += 1
            continue
        client.run_cypher(
            f"MATCH (a:Disease {{name:'{cs(head)}'}})-[r:{rel}]->(b:Disease {{name:'{cs(tail)}'}}) DELETE r")
        deleted += 1
    print(f"抽检删除 {deleted} 条，未找到 {miss}")

    total = client.run_cypher("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"]
    withq = client.run_cypher("MATCH ()-[r]->() RETURN count(r.qa_id) AS c")[0]["c"]
    for rel in RELS:
        c = client.run_cypher(f"MATCH ()-[r:{rel}]->() RETURN count(r) AS c")[0]["c"]
        print(f"  库内 {rel}: {c}")
    print(f"图谱关系总数 {total}，带 qa_id {withq}，缺 {total - withq}")


if __name__ == "__main__":
    main()
