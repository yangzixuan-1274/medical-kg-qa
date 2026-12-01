# -*- coding: utf-8 -*-
"""
大模型抽取实体和关系
流程：文本 → NER Prompt → 实体 → RE Prompt（带实体与允许关系）→ 三元组；
Python 侧做字段校验与归一，结果结构与规则法对齐，便于同一套评测。
"""
import os
from llm_client import render, chat, extract_json
from rule_ner import load_dict

VALID_TYPES = {"Disease", "Symptom", "Drug", "Examination", "Department"}
VALID_REL = {"HAS_SYMPTOM", "USES_DRUG", "BELONGS_TO", "REQUIRES_EXAM",
             "HAS_COMPLICATION", "SIMILAR_TO"}

_, ORDERED = load_dict()
# 别名 → 标准名，用于归一
ALIAS2STD = {name: std for name, (std, _) in ORDERED}


def _norm_entity(e):
    text = (e.get("text") or "").strip()
    typ = (e.get("type") or "").strip()
    if not text or typ not in VALID_TYPES:
        return None
    return {"text": text, "type": typ, "standard_name": ALIAS2STD.get(text, text)}


def llm_ner(text):
    prompt = render("ner_prompt.txt", text=text)
    raw = extract_json(chat(prompt))
    out = []
    for e in raw:
        ne = _norm_entity(e)
        if ne:
            out.append(ne)
    return out


def llm_re(text, entities):
    ent_str = "; ".join(f"{e['standard_name']}({e['type']})" for e in entities)
    prompt = render("re_prompt.txt", text=text, entities=ent_str or "无")
    raw = extract_json(chat(prompt))
    out = []
    for r in raw:
        head, rel, tail = r.get("head"), r.get("rel"), r.get("tail")
        if rel not in VALID_REL:
            continue
        out.append({
            "head": ALIAS2STD.get(head, head),
            "rel": rel,
            "tail": ALIAS2STD.get(tail, tail),
            "evidence": r.get("evidence", ""),
            "scope": r.get("scope", "general"),
        })
    return out


def extract(text):
    entities = llm_ner(text)
    relations = llm_re(text, entities)
    return {"entities": entities, "relations": relations}


if __name__ == "__main__":
    try:
        print(extract("高血压患者出现头晕，医生建议测量血压。"))
    except RuntimeError as e:
        print(e)
