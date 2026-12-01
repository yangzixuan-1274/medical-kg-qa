# -*- coding: utf-8 -*-
"""
规则法实体抽取，靠医学词典最长匹配
加载医学词典（标准名 + 别名），最长匹配优先；输出实体提及：text(原文词)、type、standard_name、start、end；仅做词典匹配，不依赖大模型。
"""
import os
import csv
import re

BASE = os.path.join(os.path.dirname(__file__), "..")
DICT = os.path.join(BASE, "data", "processed", "medical_dict.csv")


def load_dict(path=DICT):
    """返回 {别名/标准名: (standard_name, type)}，并按词长降序供最长匹配。"""
    lex = {}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            std, typ = row["standard_name"].strip(), row["type"].strip()
            names = [std] + [a for a in row["aliases"].split("|") if a]
            for n in names:
                lex[n.strip()] = (std, typ)
    # 长词优先，避免「血压」抢先于「高血压」
    ordered = sorted(lex.items(), key=lambda kv: len(kv[0]), reverse=True)
    return lex, ordered


def rule_ner(text, lex=None, ordered=None):
    if lex is None:
        lex, ordered = load_dict()
    mentions = []
    used = []  # 已占用区间，防止重叠
    for name, (std, typ) in ordered:
        if name not in text:
            continue  # 先做子串判断，避免绝大多数词跑正则
        for m in re.finditer(re.escape(name), text):
            s, e = m.start(), m.end()
            if any(not (e <= us or s >= ue) for us, ue in used):
                continue  # 与已匹配区间重叠，跳过（最长匹配已优先）
            used.append((s, e))
            mentions.append({
                "text": m.group(),
                "type": typ,
                "standard_name": std,
                "start": s,
                "end": e,
            })
    mentions.sort(key=lambda x: x["start"])
    return mentions


if __name__ == "__main__":
    lex, ordered = load_dict()
    samples = [
        "高血压患者出现头晕，医生建议测量血压。",
        "最近总是反酸、烧心，医生怀疑是胃食管反流病。",
        "癫痫可以做哪些检查？",
    ]
    for s in samples:
        print(s)
        for m in rule_ner(s, lex, ordered):
            print("  ", m)
        print()
