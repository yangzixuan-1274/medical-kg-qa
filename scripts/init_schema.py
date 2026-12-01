# -*- coding: utf-8 -*-
"""
初始化教学图的 Schema，建图并创建顶点、边标签
顶点/边标签均通过 db.createVertexLabelByJson / createEdgeLabelByJson 定义。
子图：medical_course_2026（不存在则创建）；顶点标签：5 类（Disease/Symptom/Drug/Department/Examination）；边标签：6 类（含起止约束与溯源属性 qa_id/evidence/scope/review_status）。
"""
import json
from graph_db import TuGraphClient

VERTEX = {
    "Disease": ["id", "name", "description", "department"],
    "Symptom": ["id", "name", "description"],
    "Drug": ["id", "name", "description"],
    "Department": ["id", "name", "description"],
    "Examination": ["id", "name", "description"],
}

EDGE = {
    "HAS_SYMPTOM": (["Disease", "Symptom"]),
    "USES_DRUG": (["Disease", "Drug"]),
    "BELONGS_TO": (["Disease", "Department"]),
    "REQUIRES_EXAM": (["Disease", "Examination"]),
    "HAS_COMPLICATION": (["Disease", "Disease"]),
    "SIMILAR_TO": (["Disease", "Disease"]),
}

EDGE_PROPS = ["qa_id", "evidence", "scope", "review_status"]


def _vertex_json(label, fields):
    props = [{"name": "id", "type": "STRING", "optional": False}]
    for f in fields[1:]:
        props.append({"name": f, "type": "STRING", "optional": True})
    return json.dumps({"label": label, "primary": "id", "type": "VERTEX",
                       "detach_property": True, "properties": props}, ensure_ascii=False)


def _edge_json(label, constraint):
    props = [{"name": p, "type": "STRING", "optional": True} for p in EDGE_PROPS]
    return json.dumps({"label": label, "type": "EDGE", "detach_property": True,
                       "constraints": [constraint], "properties": props}, ensure_ascii=False)


def main():
    client = TuGraphClient()
    client.login()

    # 1. 确保子图存在（已存在则忽略 500）
    client.run_cypher(
        f"CALL dbms.graph.createGraph('{client.graph}', '医疗知识图谱教学图', 2045)",
        ignore_error=True,
    )

    exist_v = client.list_labels("vertex")
    exist_e = client.list_labels("edge")

    # 2. 顶点标签（已存在则跳过）
    for label, fields in VERTEX.items():
        if label in exist_v:
            print(f"顶点标签 {label} 已存在，跳过")
            continue
        client.run_cypher(f"CALL db.createVertexLabelByJson('{_vertex_json(label, fields)}')")
        print(f"顶点标签 {label} 就绪")

    # 3. 边标签（已存在则跳过）
    for label, constraint in EDGE.items():
        if label in exist_e:
            print(f"边标签 {label} 已存在，跳过")
            continue
        client.run_cypher(f"CALL db.createEdgeLabelByJson('{_edge_json(label, constraint)}')")
        print(f"边标签 {label} 就绪")

    # 4. 输出当前 Schema
    print("\n当前图谱 Schema:", client.graph)
    print(client.get_schema())


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("初始化失败:", e)
