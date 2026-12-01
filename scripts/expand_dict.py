# -*- coding: utf-8 -*-
"""
审定清单追加词典：从候选挖掘结果中人工筛出的高质量实体，去重后并入 medical_dict.csv。
噪声（化学名、剂型、动宾、前缀拼接泛称）不并入。
"""
import os
import csv

BASE = os.path.join(os.path.dirname(__file__), "..")
DICT = os.path.join(BASE, "data", "processed", "medical_dict.csv")

# (type, standard_name, aliases)
ADD = [
    # Disease 疾病
    ("Disease", "肺癌", "原发性肺癌|支气管肺癌"),
    ("Disease", "肝癌", "肝脏恶性肿瘤"),
    ("Disease", "胃癌", "胃部恶性肿瘤"),
    ("Disease", "肠癌", "大肠癌|结直肠癌"),
    ("Disease", "肾癌", "肾恶性肿瘤"),
    ("Disease", "骨癌", "骨恶性肿瘤"),
    ("Disease", "喉癌", "喉部恶性肿瘤"),
    ("Disease", "舌癌", "舌部恶性肿瘤"),
    ("Disease", "脑瘤", "颅内肿瘤|脑肿瘤"),
    ("Disease", "脑动脉硬化", "脑动脉粥样硬化"),
    ("Disease", "肾囊肿", "肾脏囊肿"),
    ("Disease", "肝囊肿", "肝脏囊肿"),
    ("Disease", "肾积水", "肾脏积水"),
    ("Disease", "脑积水", "脑室积水"),
    ("Disease", "肝损伤", "肝脏损伤"),
    ("Disease", "脑损伤", "颅脑损伤"),
    ("Disease", "肛瘘", "肛门瘘管"),
    ("Disease", "肠梗阻", "肠道梗阻"),
    ("Disease", "脑炎", "脑膜脑炎"),
    ("Disease", "胃病", "胃部疾病"),
    ("Disease", "肌瘤", "子宫肌瘤|平滑肌瘤"),
    ("Disease", "腺瘤", "腺性肿瘤"),
    ("Disease", "胃息肉", "胃部息肉"),
    ("Disease", "肠息肉", "肠道息肉"),
    ("Disease", "鼻息肉", "鼻腔息肉"),
    ("Disease", "尿结石", "尿路结石"),
    ("Disease", "脾肿大", "脾脏肿大|脾大"),
    ("Disease", "肝肿大", "肝脏肿大|肝大"),
    ("Disease", "皮炎", "皮肤炎症"),
    ("Disease", "斜疝", "腹股沟斜疝"),
    ("Disease", "脐疝", "肚脐疝"),
    ("Disease", "股疝", "腹股沟股疝"),
    ("Disease", "脑疝", "颅脑疝"),
    ("Disease", "肉瘤", "恶性肉瘤"),
    ("Disease", "骨瘤", "骨性肿瘤"),
    ("Disease", "癔病", "癔症|歇斯底里"),
    ("Disease", "淋病", "淋球菌感染"),
    ("Disease", "前列腺癌", "前列腺恶性肿瘤"),
    ("Disease", "膀胱癌", "膀胱恶性肿瘤"),
    ("Disease", "直肠癌", "直肠恶性肿瘤"),
    ("Disease", "结肠癌", "结肠恶性肿瘤"),
    ("Disease", "宫颈癌", "宫颈恶性肿瘤"),
    # Symptom 症状
    ("Symptom", "疼痛", "疼|疼痛感"),
    ("Symptom", "耳鸣", "耳朵响|耳鸣响"),
    ("Symptom", "胸痛", "胸部疼痛"),
    ("Symptom", "咽痛", "喉咙痛|咽喉疼痛"),
    ("Symptom", "出汗", "出汗多|多汗"),
    ("Symptom", "流涕", "流鼻涕|流鼻水"),
    ("Symptom", "红肿", "发红肿胀"),
    ("Symptom", "盗汗", "夜间出汗|睡中出汗"),
    ("Symptom", "压痛", "按压疼痛"),
    ("Symptom", "脓肿", "化脓肿块"),
    ("Symptom", "肿胀", "肿起|肿涨"),
    ("Symptom", "胃痛", "胃部疼痛|胃脘痛"),
    ("Symptom", "胃胀", "胃部胀闷"),
    ("Symptom", "胀痛", "胀疼"),
    ("Symptom", "震颤", "发抖|抖动"),
    ("Symptom", "口渴", "口干|口渴多饮"),
    ("Symptom", "耳痛", "耳朵疼痛"),
    ("Symptom", "隐痛", "隐隐作痛"),
    ("Symptom", "坠胀", "下坠胀感"),
    ("Symptom", "刺痛", "针刺样痛"),
    ("Symptom", "手麻", "手指发麻|手臂麻木"),
    ("Symptom", "冷汗", "出冷汗|冷汗淋漓"),
    ("Symptom", "钝痛", "隐隐钝痛"),
    ("Symptom", "鼻涕", "鼻分泌物"),
    ("Symptom", "饱胀", "饱食胀闷"),
    ("Symptom", "腿痛", "腿部疼痛"),
    ("Symptom", "骨痛", "骨骼疼痛"),
    ("Symptom", "牙痛", "牙齿疼痛"),
    ("Symptom", "背痛", "背部疼痛"),
    ("Symptom", "剧痛", "剧烈疼痛"),
    ("Symptom", "酸痛", "酸胀疼痛"),
    ("Symptom", "脚肿", "脚部水肿|下肢脚肿"),
    ("Symptom", "鼻痒", "鼻子发痒"),
    ("Symptom", "阴痒", "外阴瘙痒"),
    ("Symptom", "寒颤", "寒战|打冷颤"),
    ("Symptom", "肌痛", "肌肉疼痛"),
    ("Symptom", "腹疼", "腹部疼痛"),
    ("Symptom", "瘙痒", "发痒|皮肤痒"),
    # Examination 检查
    ("Examination", "内镜", "内窥镜"),
    ("Examination", "肌电图", "肌电检查"),
    ("Examination", "肾活检", "肾脏穿刺活检"),
    ("Examination", "肝穿刺", "肝脏穿刺"),
    ("Examination", "肾穿刺", "肾脏穿刺"),
    # Drug 药物（仅并入明确抗生素/素类，剂型与化学名不并入）
    ("Drug", "青霉素", "盘尼西林"),
    ("Drug", "链霉素", "链霉"),
    ("Drug", "氯霉素", "氯胺苯醇"),
    ("Drug", "肝素", "肝素钠"),
    ("Drug", "红霉素", "利君沙"),
]


def main():
    rows = list(csv.DictReader(open(DICT, encoding="utf-8-sig")))
    exist = {(r["type"], r["standard_name"].strip()) for r in rows}
    added = 0
    for typ, name, aliases in ADD:
        if (typ, name) in exist:
            continue
        rows.append({"type": typ, "standard_name": name, "aliases": aliases})
        exist.add((typ, name))
        added += 1

    with open(DICT, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["type", "standard_name", "aliases"])
        w.writeheader()
        w.writerows(rows)
    print(f"词典原有 {len(rows) - added}，追加 {added}，合计 {len(rows)}")


if __name__ == "__main__":
    main()
