# -*- coding: utf-8 -*-
"""
基线问答：用固定的模板 Cypher 回答预置问题，做对照用
不经过大模型：按关键词判断意图，匹配图谱中疾病名称，生成固定 Cypher。
作为 Text2Cypher 的对照基线；大模型链路在 text2cypher.py 中实现。
"""
import re
from graph_db import TuGraphClient

REVIEW_STATUS = "课堂参考，未经医学核验"

# 意图 → (关系, 返回字段名, 中文问法)
INTENTS = [
    ("症状", "HAS_SYMPTOM", "symptom", "有哪些症状"),
    ("药", "USES_DRUG", "drug", "用什么药"),
    ("科室", "BELONGS_TO", "department", "属于哪个科室"),
    ("检查", "REQUIRES_EXAM", "examination", "做哪些检查"),
]


def _match_disease(client, question: str):
    """在图谱疾病名中找问题里出现的疾病。"""
    diseases = client.run_cypher("MATCH (d:Disease) RETURN d.name AS name")
    for d in diseases:
        if d["name"] and d["name"] in question:
            return d["name"]
    return None


def ask(question: str, client: TuGraphClient = None):
    client = client or TuGraphClient()
    client.login()
    result = {"question": question, "cypher": None, "valid": False, "answers": [],
              "evidence": [], "message": "", "review_status": REVIEW_STATUS, "mode": "baseline"}

    disease = _match_disease(client, question)
    if not disease:
        result["message"] = "当前图谱无法回答：问题中未识别到已收录的疾病。"
        return result

    intent = next((it for it in INTENTS if it[0] in question), None)
    if not intent:
        result["message"] = "当前图谱无法回答：未识别出症状/用药/科室/检查类意图。"
        return result

    _, rel, ret_field, _ = intent
    cypher = (f"MATCH (d:Disease)-[r:{rel}]->(n) WHERE d.name='{disease}' "
              f"RETURN n.name AS {ret_field}, r.qa_id AS qa_id, r.evidence AS evidence")
    result["cypher"] = cypher
    result["valid"] = True

    try:
        records = client.run_cypher(cypher)
    except Exception as e:
        result["message"] = f"数据库执行失败：{e}"
        return result

    if not records:
        result["message"] = f"图谱中未收录「{disease}」的相关{ret_field}信息。"
        return result

    for rec in records:
        result["answers"].append(rec)
        if rec.get("evidence"):
            result["evidence"].append({"qa_id": rec.get("qa_id"), "evidence": rec.get("evidence")})
    result["message"] = f"查询到 {len(records)} 条记录（模板基线）。"
    return result
