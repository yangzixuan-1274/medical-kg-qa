# -*- coding: utf-8 -*-
"""
Cypher 只读安全校验，拦截写操作
黑名单写操作关键字；允许只读子句；返回 (是否合法, 原因)。
"""
import re

WRITE_KEYWORDS = [
    "CREATE", "MERGE", "DELETE", "DETACH DELETE", "SET", "REMOVE",
    "DROP", "CALL", "FOREACH", "SUBQUERY", "LOAD CSV", "STOP",
]
READ_ONLY_CLAUSES = {"MATCH", "WHERE", "RETURN", "WITH", "ORDER BY", "LIMIT", "SKIP", "AND", "OR", "NOT"}


def validate_readonly(cypher: str):
    if not cypher or not cypher.strip():
        return False, "空查询"
    upper = cypher.upper()
    for kw in WRITE_KEYWORDS:
        if re.search(r"\b" + re.escape(kw) + r"\b", upper):
            return False, f"包含禁止的写操作关键字: {kw}"
    # 必须包含 MATCH 与 RETURN（只读检索）
    if "MATCH" not in upper:
        return False, "缺少 MATCH 子句"
    if "RETURN" not in upper:
        return False, "缺少 RETURN 子句"
    return True, "ok"


if __name__ == "__main__":
    cases = [
        ("MATCH (d:Disease)-[:HAS_SYMPTOM]->(s:Symptom) WHERE d.name='糖尿病' RETURN s.name AS symptom", True),
        ("MATCH (d:Disease) DETACH DELETE d", False),
        ("CREATE (n:Disease {name:'x'})", False),
        ("MATCH (d:Disease) SET d.description='x'", False),
    ]
    for c, expect in cases:
        ok, msg = validate_readonly(c)
        print(ok, msg, "| 预期", expect)
