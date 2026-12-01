# -*- coding: utf-8 -*-
"""
从全量语料按医学后缀模式挖掘候选实体词，统计词频，输出候选表供审阅并入词典。
不直接改词典：先落 candidate_terms.csv，按类型/频次排序，人工规则筛选后再合并。
"""
import os
import csv
import re
import collections

BASE = os.path.join(os.path.dirname(__file__), "..")
PROC = os.path.join(BASE, "data", "processed")

# 后缀 → 候选类型（长后缀优先匹配）
SUFFIX = [
    # 疾病
    ("Disease", ["综合征", "静脉曲张", "腰椎间盘突出", "椎间盘突出", "动脉硬化", "肝硬化",
                 "结石", "囊肿", "息肉", "结节", "癌", "瘤", "疝", "痔", "瘘", "溃疡",
                 "炎", "病", "症", "硬化", "缺损", "肥大", "亢进", "减退", "损伤", "破裂",
                 "扭转", "脱出", "狭窄", "梗阻", "积水", "肿大", "骨折", "脱位"]),
    # 症状
    ("Symptom", ["水肿", "麻木", "无力", "皮疹", "失眠", "消瘦", "乏力", "头晕", "头痛",
                 "咳嗽", "腹泻", "便秘", "恶心", "呕吐", "腹胀", "腹痛", "腰痛", "腰痛",
                 "痛", "疼", "晕", "咳", "泻", "秘", "肿", "痒", "麻", "颤", "慌", "闷",
                 "胀", "酸", "痰", "涕", "汗", "渴", "鸣", "血便", "便血"]),
    # 药物
    ("Drug", ["胶囊", "颗粒", "霉素", "沙星", "洛尔", "地平", "拉唑", "必利", "西林",
              "口服液", "冲剂", "软膏", "片", "丸", "素", "膏", "散", "丹"]),
    # 检查
    ("Examination", ["彩超", "B超", "CT", "MR", "镜", "电图", "胸片", "造影", "活检",
                      "常规", "化验", "测定", "穿刺", "X线", "DR"]),
]

# 停用/噪声片段（常见非实体词尾）
STOP = {"的", "了", "是", "在", "和", "与", "或", "及", "等", "我", "你", "他", "她",
        "这", "那", "有", "无", "不", "很", "最", "多", "少", "一", "二", "三", "四", "五",
        "六", "七", "八", "九", "十", "个", "种", "次", "天", "年", "月", "日", "时",
        "后", "前", "上", "下", "里", "中", "大", "小", "高", "低", "长", "短", "多",
        "少", "能", "会", "可", "要", "想", "觉", "得", "看", "做", "吃", "用", "治",
        "炎" , "症"}

CN = re.compile(r"[一-龥]")


def extract(text, counter, min_freq=2):
    for typ, suffixes in SUFFIX:
        for suf in suffixes:
            for m in re.finditer(r"[一-龥]{1,4}" + re.escape(suf), text):
                word = m.group()
                head = word[:-len(suf)]
                if len(head) < 1 or head[-1] in STOP:
                    continue
                if not CN.fullmatch(head):
                    continue
                counter[(typ, word)] += 1


def main():
    counter = collections.Counter()
    rows = list(csv.DictReader(open(os.path.join(PROC, "qa_clean.csv"), encoding="utf-8-sig")))
    for i, r in enumerate(rows):
        extract(r["question"] + " " + r["answer"], counter)
        if i % 100000 == 0:
            print(f"已扫描 {i}/{len(rows)}")

    out = os.path.join(PROC, "candidate_terms.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["type", "term", "freq"])
        for (typ, word), freq in counter.most_common():
            if freq >= 3 and len(word) <= 6:
                w.writerow([typ, word, freq])

    by_type = collections.Counter()
    for (typ, _), freq in counter.items():
        if freq >= 3:
            by_type[typ] += 1
    print("候选类型数量:", dict(by_type))
    print("Top 20:")
    for (typ, word), freq in counter.most_common(20):
        print(f"  {typ:12s} {word} {freq}")


if __name__ == "__main__":
    main()
