# -*- coding: utf-8 -*-
"""
标注子集选取：四个方向各 10 条，共 40 条
从清洗后的全量 qa_clean.csv 按四个方向均衡抽取，输出待人工标注的模板表；
实体/关系列留空，由人工填写作为评测金标准。
"""
import os
import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
PROC = os.path.join(BASE, "data", "processed")
ANN = os.path.join(BASE, "data", "annotation")
os.makedirs(ANN, exist_ok=True)

# 方向 → 标准科室关键词（匹配 qa_clean.csv 的 department 字段）
GROUPS = {
    "消化/肝病": ["消化内科"],
    "神经": ["神经内科"],
    "心血管": ["心血管内科"],
    "其他内科": ["呼吸内科", "内分泌科", "普通内科"],
}
PER_GROUP = 10  # 每组 10 条，共 40 条


def main():
    df = pd.read_csv(os.path.join(PROC, "qa_clean.csv"), dtype=str).fillna("")

    picked = []
    for group, depts in GROUPS.items():
        mask = df["department"].isin(depts)
        sub = df[mask].copy()
        # 每组内按问题长度适中优先（过短信息量不足，过长难标注）
        sub = sub.assign(plen=sub["question"].str.len())
        sub = sub[(sub["plen"] >= 8) & (sub["plen"] <= 80)]
        sub = sub.sort_values("plen").head(PER_GROUP)
        sub = sub.assign(group=group)
        picked.append(sub)

    sample = pd.concat(picked, ignore_index=True)
    sample.insert(0, "qa_id", [f"Q{idx:05d}" for idx in range(1, len(sample) + 1)])

    template = pd.DataFrame({
        "qa_id": sample["qa_id"],
        "group": sample["group"],
        "department": sample["department"],
        "question": sample["question"],
        "answer": sample["answer"],
        # —— 以下为人工标注列，格式见 annotation_guide.md ——
        "entities": "",      # JSON: [{"text":"高血压","type":"Disease"}]
        "relations": "",    # JSON: [{"head":"高血压","rel":"HAS_SYMPTOM","tail":"头晕","evidence":"原文片段","scope":"general"}]
        "note": "",
    })
    out = os.path.join(ANN, "annotation_template.csv")
    template.to_csv(out, index=False, encoding="utf-8-sig")

    print("子集条数:", len(template))
    print(template["group"].value_counts().to_string())
    print("\n已生成标注模板:", os.path.relpath(out, BASE))
    print("\n各方向样例:")
    for g in GROUPS:
        row = template[template["group"] == g].iloc[0]
        print(f"[{g}] {row['department']} | {row['question'][:40]}")


if __name__ == "__main__":
    main()
