# -*- coding: utf-8 -*-
"""
从预标注草稿生成金标准 CSV（供 scripts/evaluate.py、run_full_eval.py 使用）
  draft_entities / draft_relations 两列，再重跑本脚本即可同步到金标准。
"""
import os
import csv
import json
import re

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ANN = os.path.join(BASE, "data", "annotation")
DRAFT = os.path.join(ANN, "annotation_draft.csv")
GOLD = os.path.join(ANN, "annotation_gold.csv")

csv.field_size_limit(2 ** 31 - 1)

ENT_RE = re.compile(r"([^;()]+)\((\w+)\)")


def parse_entities(s):
    """'糖尿病(Disease);多饮(Symptom)' → [{'standard_name','type'}]"""
    out = []
    for m in ENT_RE.finditer(s or ""):
        name, typ = m.group(1).strip(), m.group(2).strip()
        if name and typ:
            out.append({"text": name, "standard_name": name, "type": typ})
    return out


def parse_relations(s):
    """'糖尿病-HAS_SYMPTOM->多饮;...' → [{'head','rel','tail'}]"""
    out = []
    for part in (s or "").split(";"):
        part = part.strip()
        if not part or "->" not in part or "-" not in part:
            continue
        left, tail = part.rsplit("->", 1)
        head, _, rel = left.rpartition("-")
        head, rel, tail = head.strip(), rel.strip(), tail.strip()
        if head and rel and tail:
            out.append({"head": head, "rel": rel, "tail": tail})
    return out


def main():
    rows = list(csv.DictReader(open(DRAFT, encoding="utf-8-sig")))
    out = []
    for r in rows:
        ents = parse_entities(r.get("draft_entities", ""))
        rels = parse_relations(r.get("draft_relations", ""))
        out.append({
            "qa_id": r["qa_id"],
            "group": r.get("group", ""),
            "department": r.get("department", ""),
            "entities": json.dumps(ents, ensure_ascii=False),
            "relations": json.dumps(rels, ensure_ascii=False),
        })

    with open(GOLD, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["qa_id", "group", "department", "entities", "relations"])
        w.writeheader()
        w.writerows(out)

    n_e = sum(len(json.loads(r["entities"])) for r in out)
    n_r = sum(len(json.loads(r["relations"])) for r in out)
    empty = [r["qa_id"] for r in out if not json.loads(r["entities"]) and not json.loads(r["relations"])]
    print(f"金标准生成：{len(out)} 条，实体 {n_e} 个，关系 {n_r} 条 → {GOLD}")
    if empty:
        print(f"注意：{len(empty)} 条金标准为空 → {'、'.join(empty)}")


if __name__ == "__main__":
    main()
