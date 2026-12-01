# -*- coding: utf-8 -*-
"""
规则法关系抽取，按句式触发词匹配
在规则 NER 结果基础上，按句式模式判断疾病与其他实体的关系；
保留证据片段，并对「建议/可以做」类句式标记 case_specific。
"""
import os
import re
from rule_ner import load_dict, rule_ner

# 句式模式：(关系, 触发词, 默认 scope)
PATTERNS = [
    ("HAS_SYMPTOM", ["出现", "伴有", "表现为", "症状", "感觉", "老是", "经常"], "general"),
    ("RECOMMENDS_EXAM", ["建议", "可以做", "需要做", "检查", "测量", "脑电图", "MR", "心电图"], "case_specific"),
    ("USES_DRUG", ["服用", "吃", "用", "药物", "阿司匹林", "党参", "硝苯地平", "二甲双胍"], "general"),
    ("BELONGS_TO", ["属于", "挂", "科室", "心内科", "消化内科", "神经内科"], "general"),
]


def _evidence(text, head_end, tail_start):
    """取实体所在整句作为证据；按标点切句，避免跨位置时片段被裁空。"""
    if not text:
        return ""
    # 按句号/问号/感叹号/分号/换行切成句段，并记录每段在原文中的起止偏移
    segments = []
    for m in re.finditer(r"[^。！？!?；;\n]+", text):
        segments.append((m.start(), m.end(), m.group(0)))
    pos = min(head_end, tail_start)
    for st, en, seg in segments:
        if st <= pos <= en:
            return seg.strip("，。,. ")
    # 兜底：取两实体相邻窗口
    s = max(0, min(head_end, tail_start) - 10)
    e = min(len(text), max(head_end, tail_start) + 10)
    return text[s:e].strip("，。,. ")


def rule_re(text, mentions=None, question: str = ""):
    if mentions is None:
        _, ordered = load_dict()
        mentions = rule_ner(text, ordered=ordered)
    diseases = [m for m in mentions if m["type"] == "Disease"]
    relations = []
    for rel, triggers, scope in PATTERNS:
        tail_type = {
            "HAS_SYMPTOM": "Symptom",
            "RECOMMENDS_EXAM": "Examination",
            "USES_DRUG": "Drug",
            "BELONGS_TO": "Department",
        }[rel]
        tails = [m for m in mentions if m["type"] == tail_type]
        # BELONGS_TO 收紧：必须问句出现归属句式，且疾病本身出现在问句中，
        # 避免把答案里顺带提到的疾病/科室误连成归属关系。
        if rel == "BELONGS_TO":
            dept_pattern = ["属于", "挂什么科", "挂哪个科", "哪个科", "什么科", "看什么科", "归哪个科"]
            if not any(p in (question or text) for p in dept_pattern):
                continue
        for d in diseases:
            for t in tails:
                # 归属关系：疾病必须在问句中被提及
                if rel == "BELONGS_TO" and question and d["text"] not in question:
                    continue
                # 疾病在前、实体在后，或同句内距离较近
                between = text[d["end"]:t["start"]] if t["start"] >= d["end"] else text[t["end"]:d["start"]]
                hit = any(tr in between or tr in text for tr in triggers)
                if hit:
                    relations.append({
                        "head": d["standard_name"],
                        "rel": rel,
                        "tail": t["standard_name"],
                        "evidence": _evidence(text, d["end"], t["start"]),
                        "scope": scope,
                    })
    # 去重
    seen, uniq = set(), []
    for r in relations:
        k = (r["head"], r["rel"], r["tail"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    return uniq


if __name__ == "__main__":
    samples = [
        "高血压患者出现头晕，医生建议测量血压。",
        "癫痫可以做哪些检查？",
        "糖尿病患者多饮多尿，服用二甲双胍。",
    ]
    for s in samples:
        print(s)
        print("  实体:", [(m["standard_name"], m["type"]) for m in rule_ner(s)])
        for r in rule_re(s):
            print("  关系:", r)
        print()
