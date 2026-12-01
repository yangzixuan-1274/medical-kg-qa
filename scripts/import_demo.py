# -*- coding: utf-8 -*-
"""
基础样例数据导入：9 个节点、6 条关系
兼容说明：本版本 TuGraph 的 MERGE / upsertVertex 过程存在 500 兼容问题，
因此采用「先按主键查询判重 + CREATE 写入」的方式，可重复运行不产生重复数据。
"""
from graph_db import TuGraphClient

REVIEW = "未经医学核验，仅供参考"

# (label, id, name, description, 额外属性)
NODES = [
    ("Disease", "d1", "糖尿病", "以高血糖为特征的代谢性疾病", {"department": "内分泌科"}),
    ("Disease", "d2", "高血压", "动脉血压持续升高的慢性病", {"department": "心内科"}),
    ("Disease", "d3", "癫痫", "反复发作的慢性脑部疾病", {"department": "神经内科"}),
    ("Symptom", "s1", "多饮", "口渴饮水增多", {}),
    ("Symptom", "s2", "多尿", "排尿次数与尿量增多", {}),
    ("Symptom", "s3", "头晕", "头昏眩晕感", {}),
    ("Drug", "g1", "二甲双胍", "2型糖尿病常用口服降糖药", {}),
    ("Examination", "e1", "头颅MR", "头颅磁共振检查", {}),
    ("Department", "dep1", "心内科", "心血管内科", {}),
]

# (rel, 起点label, 起点id, 终点label, 终点id, evidence, scope, qa_id)
EDGES = [
    ("HAS_SYMPTOM", "Disease", "d1", "Symptom", "s1", "糖尿病常见多饮", "general", "Q001"),
    ("HAS_SYMPTOM", "Disease", "d1", "Symptom", "s2", "糖尿病常见多尿", "general", "Q001"),
    ("HAS_SYMPTOM", "Disease", "d2", "Symptom", "s3", "高血压可伴头晕", "general", "Q002"),
    ("USES_DRUG", "Disease", "d1", "Drug", "g1", "医嘱使用二甲双胍", "general", "Q003"),
    ("REQUIRES_EXAM", "Disease", "d3", "Examination", "e1", "建议行头颅MR检查", "case_specific", "Q004"),
    ("BELONGS_TO", "Disease", "d2", "Department", "dep1", "高血压属心内科", "general", "Q005"),
]


def _node_exists(client, label, nid):
    return len(client.run_cypher(f"MATCH (n:{label} {{id:'{nid}'}}) RETURN n.id AS id")) > 0


def _edge_exists(client, rel, hid, tid):
    return len(client.run_cypher(
        f"MATCH (a {{id:'{hid}'}})-[r:{rel}]->(b {{id:'{tid}'}}) RETURN type(r) AS rel")) > 0


def main():
    client = TuGraphClient()
    client.login()

    n_count = 0
    for label, nid, name, desc, extra in NODES:
        if _node_exists(client, label, nid):
            continue
        props = f"id:'{nid}', name:'{name}', description:'{desc}'"
        for k, v in extra.items():
            props += f", {k}:'{v}'"
        client.run_cypher(f"CREATE (n:{label} {{{props}}}) RETURN n.id AS id")
        n_count += 1
    print(f"新增节点 {n_count} 个（图内现有 {len(NODES)} 个基础样例节点）")

    e_count = 0
    for rel, hl, hid, tl, tid, ev, scope, qa in EDGES:
        if _edge_exists(client, rel, hid, tid):
            continue
        client.run_cypher(
            f"MATCH (a:{hl} {{id:'{hid}'}}), (b:{tl} {{id:'{tid}'}}) "
            f"CREATE (a)-[r:{rel}]->(b) SET r.qa_id='{qa}', r.evidence='{ev}', "
            f"r.scope='{scope}', r.review_status='{REVIEW}' RETURN type(r) AS rel"
        )
        e_count += 1
    print(f"新增关系 {e_count} 条（图内现有 {len(EDGES)} 条基础关系）")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("导入失败:", e)
