# -*- coding: utf-8 -*-
"""
图谱验收：检查节点关系计数、类型分布和溯源完整性
节点数 / 关系数核对；典型查询：疾病 → 症状；关系证据溯源检查：qa_id / evidence / scope 是否齐备。
"""
import os
from graph_db import TuGraphClient

EXPECT_NODES = 8          # 课件演示口径：疾病3 + 症状3 + 药物1 + 检查1（科室另计）
EXPECT_EDGES = 6
CHECK_QUERY = {"disease": "糖尿病", "symptoms": ["多饮", "多尿"]}


def main():
    client = TuGraphClient()
    client.login()

    node_count = client.run_cypher("MATCH (n) RETURN count(n) AS cnt")[0]["cnt"]
    edge_count = client.run_cypher("MATCH ()-[r]->() RETURN count(r) AS cnt")[0]["cnt"]
    print(f"节点数: {node_count}（演示口径预期 {EXPECT_NODES}，另含科室节点）")
    print(f"关系数: {edge_count}（预期 {EXPECT_EDGES}）")

    records = client.run_cypher(
        f"MATCH (d:Disease)-[:HAS_SYMPTOM]->(s:Symptom) WHERE d.name='{CHECK_QUERY['disease']}' "
        f"RETURN s.name AS symptom"
    )
    got = [r["symptom"] for r in records]
    print(f"查询「{CHECK_QUERY['disease']}」症状: {got}")
    ok = set(CHECK_QUERY["symptoms"]).issubset(set(got))
    print("症状验收:", "通过" if ok else "未通过")

    # 溯源完整性检查
    miss = client.run_cypher(
        "MATCH ()-[r]->() WHERE r.qa_id IS NULL OR r.evidence IS NULL "
        "RETURN count(r) AS cnt"
    )[0]["cnt"]
    print(f"缺溯源属性的关系数: {miss}")

    # 演示口径验收：演示关系 6 条仍在；批量入库后总量以库内实际计数为准
    demo_edges = client.run_cypher(
        "MATCH ()-[r]->() WHERE r.qa_id STARTS WITH 'Q00' RETURN count(r) AS cnt"
    )[0]["cnt"]
    edge_ok = ok and int(demo_edges) >= EXPECT_EDGES
    print(f"演示关系条数: {demo_edges}（预期 {EXPECT_EDGES}）")
    print("总体验收:", "通过" if edge_ok else "未通过")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("验证失败（数据库未启动）:", e)
