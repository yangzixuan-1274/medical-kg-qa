# -*- coding: utf-8 -*-
"""
预标注草稿 → 金标准 的人工审改辅助（规则化精炼）
按 data/annotation/annotation_guide.md 的三条硬约束清理 draft：
  1) 关系 head 必须是本条问答的「主疾病」（question 最先出现者；question 无则 answer 前 60 字首个），
     剔除「并列鉴别疾病被当成关系主体」的共现误标；
  2) tail 过长（症状 > 12 字 / 疾病 > 15 字）的细碎描述不作为实体；
  3) evidence 含否定词的（不是/并非/排除/非…）不标正向关系。
输入 annotation_draft.csv，输出 annotation_gold.csv + annotation_gold_changes.csv（逐条改动留痕）。
"""
import os
import csv
import json

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ANN = os.path.join(BASE, "data", "annotation")
DRAFT = os.path.join(ANN, "annotation_draft.csv")
GOLD = os.path.join(ANN, "annotation_gold.csv")
CHANGES = os.path.join(ANN, "annotation_gold_changes.csv")

csv.field_size_limit(2 ** 31 - 1)

VALID_REL = {"HAS_SYMPTOM", "USES_DRUG", "BELONGS_TO", "REQUIRES_EXAM",
             "RECOMMENDS_EXAM", "HAS_COMPLICATION", "SIMILAR_TO"}
NEG = ("不是", "并非", "排除", "非", "无", "否认", "不考虑", "不太可能")
TAIL_MAX = {"Symptom": 12, "Drug": 14, "Examination": 14, "Department": 10, "Disease": 15}


def parse_entities(s):
    import re
    out = []
    for m in re.finditer(r"([^;()]+)\((\w+)\)", s or ""):
        name, typ = m.group(1).strip(), m.group(2).strip()
        if name and typ:
            out.append({"text": name, "standard_name": name, "type": typ})
    return out


def parse_relations(s):
    out = []
    for part in (s or "").split(";"):
        part = part.strip()
        if not part or "->" not in part:
            continue
        left, tail = part.rsplit("->", 1)
        head, _, rel = left.rpartition("-")
        head, rel, tail = head.strip(), rel.strip(), tail.strip()
        if head and rel and tail:
            out.append({"head": head, "rel": rel, "tail": tail})
    return out


def pick_main_disease(question, answer, diseases):
    """question 中最先出现的疾病优先；否则 answer 前 60 字首个；否则取最短名。
    兼容简称：疾病名 ≥50% 的字出现在 question 中且首字相同，也算命中（如「心肌梗死」↔「心梗」）。"""
    if not diseases:
        return ""
    def hit_q(d):
        if d in question:
            return question.find(d)
        if d and d[0] in question and sum(1 for ch in d if ch in question) / len(d) >= 0.5:
            return question.find(d[0])
        return -1
    in_q = [(hit_q(d), d) for d in diseases if hit_q(d) >= 0]
    if in_q:
        in_q.sort()
        return in_q[0][1]
    head = answer[:60]
    in_a = [(head.find(d), d) for d in diseases if d in head]
    if in_a:
        in_a.sort()
        return in_a[0][1]
    return min(diseases, key=len)


def same_subject(head, main_dis):
    """head 与主疾病是否为同一主体（互相包含，或共享 ≥2 字后缀，如「早搏」/「心脏早搏」）。"""
    if not head or not main_dis:
        return False
    if head == main_dis or head in main_dis or main_dis in head:
        return True
    n = 0
    while n < min(len(head), len(main_dis)) and head[-1 - n] == main_dis[-1 - n]:
        n += 1
    return n >= 2


def main():
    rows = list(csv.DictReader(open(DRAFT, encoding="utf-8-sig")))
    gold, changes = [], []
    for r in rows:
        qid = r["qa_id"]
        q, a = r.get("question", ""), r.get("answer", "")
        ents_all = parse_entities(r.get("draft_entities", ""))
        rels_all = []

        # 关系：优先用带 evidence 的 draft_relations_json
        raw_json = (r.get("draft_relations_json") or "").strip()
        if raw_json:
            try:
                for x in json.loads(raw_json):
                    rels_all.append({"head": x.get("head", ""), "rel": x.get("rel", ""),
                                     "tail": x.get("tail", ""), "evidence": x.get("evidence", ""),
                                     "scope": x.get("scope", "general")})
            except Exception:
                rels_all = []
        if not rels_all:
            rels_all = parse_relations(r.get("draft_relations", ""))

        diseases = [e["text"] for e in ents_all if e["type"] == "Disease"]
        main_dis = pick_main_disease(q, a, diseases)

        ents_out, seen_e = [], set()
        rels_out, seen_r = [], set()
        for x in rels_all:
            head, rel, tail = x["head"], x["rel"], x["tail"]
            ev = (x.get("evidence") or "").strip()
            reason = ""
            if not same_subject(head, main_dis):
                reason = f"head≠主疾病({main_dis})"
            elif rel not in VALID_REL:
                reason = "关系类型非法"
            elif any(n in ev for n in NEG):
                reason = "证据含否定"
            else:
                # tail 过长
                ttype = next((e["type"] for e in ents_all if e["text"] == tail), "Symptom")
                if len(tail) > TAIL_MAX.get(ttype, 12):
                    reason = f"tail过长({len(tail)}字)"
            if reason:
                changes.append({"qa_id": qid, "task": "RE", "item": f"{head}-{rel}->{tail}",
                                "action": "drop", "reason": reason})
                continue
            key = (head, rel, tail)
            if key in seen_r:
                continue
            seen_r.add(key)
            rels_out.append({"head": head, "rel": rel, "tail": tail,
                             "evidence": ev, "scope": x.get("scope", "general")})

        # 实体：主疾病 + 所有 tail + 长度合规的其他实体
        keep_names = {main_dis} | {x["tail"] for x in rels_out}
        for e in ents_all:
            name, typ = e["text"], e["type"]
            if name in seen_e:
                continue
            if len(name) > TAIL_MAX.get(typ, 12) and name not in keep_names:
                changes.append({"qa_id": qid, "task": "NER", "item": f"{name}({typ})",
                                "action": "drop", "reason": f"名称过长({len(name)}字)"})
                continue
            seen_e.add(name)
            ents_out.append({"text": name, "standard_name": name, "type": typ})
        for n in keep_names:
            if n and n not in seen_e:
                seen_e.add(n)
                ents_out.append({"text": n, "standard_name": n, "type": "Disease"})

        gold.append({"qa_id": qid, "group": r.get("group", ""), "department": r.get("department", ""),
                     "main_disease": main_dis,
                     "entities": json.dumps(ents_out, ensure_ascii=False),
                     "relations": json.dumps(rels_out, ensure_ascii=False)})

    with open(GOLD, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["qa_id", "group", "department", "main_disease", "entities", "relations"])
        w.writeheader()
        w.writerows(gold)
    with open(CHANGES, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["qa_id", "task", "item", "action", "reason"])
        w.writeheader()
        w.writerows(changes)

    n_e = sum(len(json.loads(g["entities"])) for g in gold)
    n_r = sum(len(json.loads(g["relations"])) for g in gold)
    no_main = [g["qa_id"] for g in gold if not g["main_disease"]]
    no_rel = [g["qa_id"] for g in gold if not json.loads(g["relations"])]
    print(f"金标准：{len(gold)} 条 | 实体 {n_e} | 关系 {n_r}")
    print(f"审改剔除：{len(changes)} 项（RE {sum(1 for c in changes if c['task']=='RE')} / NER {sum(1 for c in changes if c['task']=='NER')}）")
    print(f"无主疾病：{len(no_main)} 条 {no_main}")
    print(f"零关系：{len(no_rel)} 条 {no_rel}")
    print(f"→ {GOLD}\n→ {CHANGES}")


if __name__ == "__main__":
    main()
