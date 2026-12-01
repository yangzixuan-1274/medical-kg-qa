# -*- coding: utf-8 -*-
"""
Text2Cypher 问答编排：生成 Cypher、校验、执行、组织回答
问题 → Schema 感知 Prompt 生成 Cypher → 只读校验 → TuGraph 执行 → 组织自然语言回答。
校验不通过：拦截并返回提示，不执行；生成 // NO_ANSWER：返回“当前图谱无法回答”的自然提示；结果附带证据来源 qa_id / evidence 与审核状态；消融开关：use_schema / use_evidence / use_guard，供对照实验逐一切换。
"""
import re
from llm_client import render, chat
from cypher_guard import validate_readonly
from graph_db import TuGraphClient

REVIEW_STATUS = "课堂参考，未经医学核验"


def _strip_fence(text: str) -> str:
    """去掉模型可能包裹的 Markdown 代码块围栏。"""
    t = text.strip()
    t = re.sub(r"^```(?:cypher|json| Cypher)?", "", t).strip()
    t = re.sub(r"```$", "", t).strip()
    return t


def _apply_switch(prompt: str, use_schema: bool, use_evidence: bool) -> str:
    """按消融开关裁剪 Prompt：no_schema 去掉 Schema 段；no_evidence 去掉溯源字段要求。"""
    if not use_schema:
        prompt = re.sub(
            r"【图谱 Schema】.*?(?=【生成要求】)",
            "【图谱 Schema】\n（本对照实验：不向模型提供 Schema 定义）\n\n",
            prompt, flags=re.S,
        )
    if not use_evidence:
        prompt = prompt.replace("、evidence、qa_id", "").replace("evidence、qa_id", "")
        prompt = re.sub(r",\s*r\.qa_id AS source, r\.evidence AS evidence", "", prompt)
    return prompt


def generate_cypher(question: str, use_schema: bool = True, use_evidence: bool = True) -> str:
    prompt = render("text2cypher_prompt.txt", question=question)
    prompt = _apply_switch(prompt, use_schema, use_evidence)
    return _strip_fence(chat(prompt))


def answer(question: str, client: TuGraphClient = None,
           use_schema: bool = True, use_evidence: bool = True, use_guard: bool = True):
    result = {"question": question, "cypher": None, "valid": False,
              "answers": [], "evidence": [], "message": "", "review_status": REVIEW_STATUS,
              "mode": "text2cypher"}
    try:
        cypher = generate_cypher(question, use_schema, use_evidence)
    except Exception as e:
        msg = str(e)
        result["message"] = f"大模型未配置：{e}" if msg.startswith("未配置") else f"大模型调用失败：{e}"
        return result

    result["cypher"] = cypher
    if "NO_ANSWER" in cypher.upper():
        result["message"] = "当前图谱无法回答：尚未建立问题所需的关联。"
        return result

    if use_guard:
        ok, reason = validate_readonly(cypher)
        if not ok:
            result["message"] = f"查询被安全校验拦截：{reason}"
            return result
    result["valid"] = True

    client = client or TuGraphClient()
    try:
        client.login()
        records = client.run_cypher(cypher)
    except Exception as e:
        result["message"] = f"数据库执行失败：{e}"
        return result

    if not records:
        result["message"] = "当前图谱中未查到相关记录。"
        return result

    for rec in records:
        result["answers"].append(rec)
        if rec.get("evidence"):
            result["evidence"].append({"qa_id": rec.get("qa_id"), "evidence": rec.get("evidence")})
    result["message"] = f"查询到 {len(records)} 条记录。"
    return result


if __name__ == "__main__":
    import json
    print(json.dumps(answer("糖尿病有哪些常见症状？"), ensure_ascii=False, indent=2))
