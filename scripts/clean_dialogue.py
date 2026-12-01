# -*- coding: utf-8 -*-
"""
阶段2 · 中文医疗对话数据集清洗与抽样（替代 cMedQA 流程）

输入：
  C:\\Users\\DELL\\Desktop\\专业综合实践\\3\\Chinese Medical Dialogue Dataset 中文医疗对话数据集
  下各分科 CSV，字段 department,title,ask,answer，编码 GB18030。

输出（data/processed/）：
  qa_clean.csv       清洗后问答对（分层抽样，供规则抽取与入库）
  field_mapping.csv  字段处置记录
  clean_report.txt   清洗统计、科室归并与丢弃原因

清洗规则：
  1. GB18030 解码；文本去首尾空白、合并连续空白；
  2. 过滤：ask/answer 为空、答案短于 10 字；问题+答案去重；
  3. 科室：原始科室映射到标准科室（DEPT_MAP），未命中归「其他」；
  4. 分层抽样：每个标准科室按上限抽样，控制入库语料规模；
  5. 保留溯源：source_file、原始 department、title、ask、answer。
"""
import os
import re
import glob
import csv
import random
import collections

BASE = os.path.join(os.path.dirname(__file__), "..")
SRC_ROOT = r"C:\Users\DELL\Desktop\专业综合实践\3\Chinese Medical Dialogue Dataset 中文医疗对话数据集\chinese medical dialogue_datasets"
OUT = os.path.join(BASE, "data", "processed")
os.makedirs(OUT, exist_ok=True)

MIN_ANS_LEN = 10
SAMPLE_PER_DEPT = 800   # 每个标准科室抽样上限
RANDOM_SEED = 20261129

# 原始科室 → 标准科室（240 个原始标签归并到 18 个标准科室）
DEPT_MAP = {
    # 心血管
    "心血管科": "心血管内科", "心血管": "心血管内科", "血管科": "心血管内科", "心外科": "心血管内科",
    "心脏内粘液瘤": "心血管内科", "动脉导管未闭": "心血管内科", "复杂先心病": "心血管内科",
    # 神经
    "神经科": "神经内科", "神经内科": "神经内科", "神经脑外科": "神经内科", "脑瘤": "神经内科",
    "脑动脉瘤": "神经内科", "脑胶质瘤": "神经内科", "胶质瘤": "神经内科", "神经胶质瘤": "神经内科",
    "脑血管瘤": "神经内科", "颅内肿瘤": "神经内科", "脑垂体腺瘤": "神经内科", "垂体瘤": "神经内科",
    "垂体腺瘤": "神经内科", "听神经瘤": "神经内科", "颅咽管瘤": "神经内科", "脊髓肿瘤": "神经内科",
    "蛛网膜囊肿": "神经内科", "星形细胞瘤": "神经内科",
    # 消化
    "消化科": "消化内科", "肝胆科": "消化内科", "肝病科": "消化内科", "肛肠科": "消化内科",
    "肛肠": "消化内科", "普外科": "普通外科", "普通外科": "普通外科", "外科": "普通外科",
    "疝气": "普通外科", "脊柱外科": "普通外科", "关节科": "普通外科", "手足外科": "普通外科",
    "骨外科": "普通外科", "普外科": "普通外科",
    # 呼吸
    "呼吸科": "呼吸内科", "肺癌": "呼吸内科", "肺腺癌": "呼吸内科", "气管肿瘤": "呼吸内科",
    # 内分泌
    "内分泌科": "内分泌科", "甲状腺癌": "内分泌科", "甲状腺腺瘤": "内分泌科", "乳腺科": "内分泌科",
    "乳腺纤维腺瘤": "内分泌科", "乳腺炎": "内分泌科", "乳腺癌": "内分泌科", "炎性乳腺癌": "内分泌科",
    "早期乳腺癌": "内分泌科",
    # 泌尿/男科
    "泌尿科": "泌尿外科", "泌尿外科": "泌尿外科", "前列腺炎": "泌尿外科", "前列腺增生": "泌尿外科",
    "前列腺增生症": "泌尿外科", "前列腺囊肿": "泌尿外科", "前列腺脓肿": "泌尿外科", "前列腺痛": "泌尿外科",
    "前列腺钙化": "泌尿外科", "前列腺结石": "泌尿外科", "前列腺癌": "泌尿外科", "前列腺异位": "泌尿外科",
    "泌尿系统感染": "泌尿外科", "泌尿系结石": "泌尿外科", "附睾炎": "泌尿外科", "急性附睾炎": "泌尿外科",
    "睾丸炎": "泌尿外科", "精索静脉曲张": "泌尿外科", "精囊炎": "泌尿外科", "睾丸肿瘤": "泌尿外科",
    "睾丸癌": "泌尿外科", "睾丸囊肿": "泌尿外科", "睾丸畸形": "泌尿外科", "睾丸扭转": "泌尿外科",
    "肾癌": "泌尿外科", "肾内科": "泌尿外科", "肾盂癌": "泌尿外科", "肾肿瘤": "泌尿外科",
    "肾错构瘤": "泌尿外科", "膀胱癌": "泌尿外科", "尿道癌": "泌尿外科", "输尿管肿瘤": "泌尿外科",
    "男科": "泌尿外科", "早泄": "泌尿外科", "原发性早泄": "泌尿外科", "阳痿": "泌尿外科",
    "阳痿早泄": "泌尿外科", "勃起功能障碍": "泌尿外科", "男性功能障碍": "泌尿外科", "性交障碍": "泌尿外科",
    "性障碍": "泌尿外科", "性冷淡": "泌尿外科", "不射精症": "泌尿外科", "逆行射精": "泌尿外科",
    "遗精": "泌尿外科", "死精症": "泌尿外科", "男性不育": "泌尿外科", "龟头炎": "泌尿外科",
    "包皮包茎": "泌尿外科", "包皮过长": "泌尿外科", "阴茎癌": "泌尿外科", "阴茎结核": "泌尿外科",
    "阴茎硬结症": "泌尿外科", "阴茎异常勃起": "泌尿外科", "阴虱": "泌尿外科", "阴囊湿疹": "泌尿外科",
    # 妇产/生殖
    "妇产科": "妇产科", "产科": "妇产科", "妇科": "妇产科", "计划生育": "妇产科",
    "生殖医学科": "妇产科", "辅助生殖技术": "妇产科", "卵巢癌": "妇产科", "宫颈癌": "妇产科",
    "子宫癌": "妇产科", "外阴肿瘤": "妇产科", "外阴癌": "妇产科", "外阴脂肪瘤": "妇产科",
    "外阴乳头状瘤": "妇产科", "外阴平滑肌肉瘤": "妇产科", "外阴浸润性鳞癌": "妇产科",
    "阴道癌": "妇产科", "妇科肿瘤": "妇产科",
    # 儿科
    "新生儿科": "儿科", "儿科其他": "儿科", "小儿血管瘤": "儿科", "小儿血液肿瘤": "儿科",
    "小儿骨肿瘤": "儿科", "小儿口腔科": "儿科",
    # 肿瘤
    "肿瘤科": "肿瘤科", "肿瘤疾病": "肿瘤科", "肿瘤与疼痛": "肿瘤科", "食管癌": "肿瘤科",
    "直肠癌": "肿瘤科", "胃癌": "肿瘤科", "肠癌": "肿瘤科", "结肠癌": "肿瘤科", "大肠癌": "肿瘤科",
    "结直肠癌": "肿瘤科", "胰腺癌": "肿瘤科", "胰腺肿瘤": "肿瘤科", "胰腺囊肿": "肿瘤科",
    "贲门癌": "肿瘤科", "小肠肿瘤": "肿瘤科", "胆囊肿瘤": "肿瘤科", "胆管癌": "肿瘤科",
    "肝癌": "肿瘤科", "肝血管瘤": "肿瘤科", "淋巴癌": "肿瘤科", "淋巴瘤": "肿瘤科",
    "非霍奇金淋巴瘤": "肿瘤科", "霍奇金淋巴瘤": "肿瘤科", "骨髓瘤": "肿瘤科", "多发性骨髓瘤": "肿瘤科",
    "骨癌": "肿瘤科", "骨肿瘤": "肿瘤科", "骨巨细胞瘤": "肿瘤科", "骨样骨瘤": "肿瘤科",
    "皮肤肿瘤": "肿瘤科", "软组织肿瘤": "肿瘤科", "软组织肉瘤": "肿瘤科", "肉瘤": "肿瘤科",
    "脂肪肉瘤": "肿瘤科", "纤维肉瘤": "肿瘤科", "黑色素瘤": "肿瘤科", "胸腺瘤": "肿瘤科",
    "胸腺囊肿": "肿瘤科", "胸腺癌": "肿瘤科", "纵隔肿瘤": "肿瘤科", "鼻腔肿瘤": "肿瘤科",
    "鼻咽癌": "肿瘤科", "中耳癌": "肿瘤科", "口腔癌": "肿瘤科", "口腔颌面肿瘤": "肿瘤科",
    "舌癌": "肿瘤科", "牙龈癌": "肿瘤科", "牙龈瘤": "肿瘤科", "唇癌": "肿瘤科",
    "皮肤纤维瘤": "肿瘤科", "脂肪瘤": "肿瘤科", "错构瘤": "肿瘤科", "纤维瘤": "肿瘤科",
    "软纤维瘤": "肿瘤科", "炎性乳腺癌": "肿瘤科", "原位癌": "肿瘤科", "鳞状细胞癌": "肿瘤科",
    "肠系膜肿瘤": "肿瘤科", "肠系膜囊肿": "肿瘤科", "胃肠道癌": "肿瘤科", "胃恶性淋巴瘤": "肿瘤科",
    "胃平滑肌瘤": "肿瘤科", "胃畸胎瘤": "肿瘤科", "残胃癌": "肿瘤科", "肠肿瘤": "肿瘤科",
    "肠血管瘤": "肿瘤科", "食管平滑肌瘤": "肿瘤科", "食管良性病变": "肿瘤科",
    "泌尿系肿瘤疾病": "肿瘤科", "眼肿瘤": "肿瘤科", "眼眶病眼肿瘤": "肿瘤科", "颈部血管瘤": "肿瘤科",
    "蔓状血管瘤": "肿瘤科", "小儿肿瘤": "肿瘤科", "非骨化性纤维瘤": "肿瘤科", "骨瘤": "肿瘤科",
    "间质瘤": "肿瘤科", "囊肿": "肿瘤科",
    # 五官/皮肤/其他
    "耳鼻喉科": "耳鼻喉科", "眼科": "眼科", "口腔科": "口腔科", "皮肤科": "皮肤科",
    "皮肤顽症": "皮肤科", "精神心理": "精神心理科", "精神疾病": "精神心理科", "感染科": "感染科",
    "传染病": "感染科", "结核病": "感染科", "性病科": "皮肤科", "营养保健科": "其他",
    "内科": "普通内科", "普通内科": "普通内科", "呼吸内科": "呼吸内科",
    "整形科": "其他", "美容": "其他", "急诊科": "其他", "体检": "其他", "中医科": "其他",
    "烧伤科": "其他", "健身": "其他", "减肥": "其他", "生活疾病": "其他",
    "颌面外科": "其他", "关节外科": "普通外科",
}


def clean_text(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def norm_department(raw: str) -> str:
    raw = (raw or "").strip()
    return DEPT_MAP.get(raw, "其他")


def main():
    random.seed(RANDOM_SEED)
    files = sorted(glob.glob(os.path.join(SRC_ROOT, "**", "*.csv"), recursive=True))
    stats = collections.Counter()
    by_dept = collections.defaultdict(list)
    seen = set()

    for f in files:
        with open(f, encoding="gb18030", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                stats["rows_raw"] += 1
                ask = clean_text(row.get("ask"))
                title = clean_text(row.get("title"))
                answer = clean_text(row.get("answer"))
                raw_dep = clean_text(row.get("department"))
                if not ask or not answer:
                    stats["dropped_empty"] += 1
                    continue
                if len(answer) < MIN_ANS_LEN:
                    stats["dropped_short_answer"] += 1
                    continue
                question = title if title and len(title) <= 30 else ask
                key = (question, answer)
                if key in seen:
                    stats["dropped_dup"] += 1
                    continue
                seen.add(key)
                dept = norm_department(raw_dep)
                by_dept[dept].append({
                    "question": question,
                    "ask": ask,
                    "answer": answer,
                    "department": dept,
                    "raw_department": raw_dep,
                    "source_file": os.path.basename(f),
                })
                stats["rows_clean"] += 1

    # 全量有效 QA（主输出，供全量规则抽取与入库）
    full = [r for rows in by_dept.values() for r in rows]
    fieldnames = ["question", "ask", "answer", "department", "raw_department", "source_file"]
    with open(os.path.join(OUT, "qa_clean.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(full)
    stats["qa_pairs_final"] = len(full)

    # 分层抽样子集（供人工标注参考，不影响全量入库）
    sampled = []
    for dept, rows in by_dept.items():
        random.shuffle(rows)
        take = rows[:SAMPLE_PER_DEPT]
        sampled.extend(take)
        stats[f"sample_{dept}"] = len(take)
    with open(os.path.join(OUT, "subset_sample.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sampled)

    # 字段处置记录
    mapping = [
        ["department", "对话 CSV", "原始科室标签", "归并到 18 个标准科室", "Department 节点依据", "未命中归「其他」", "department 字段"],
        ["title", "对话 CSV", "问题标题", "保留；过长时退回 ask", "问题概括", "去空白", "question 字段"],
        ["ask", "对话 CSV", "患者病情描述", "保留并清洗", "NER/RE 原文来源", "去空白、合并连续空白", "ask 字段（辅助证据）"],
        ["answer", "对话 CSV", "医生回答（answer 字段）", "保留并清洗", "答案本体 + 关系证据，优先级高于问题", "过滤 <10 字、去重", "answer 字段"],
        ["source_file", "派生", "来源分科文件", "保留", "溯源", "—", "source_file 属性"],
    ]
    with open(os.path.join(OUT, "field_mapping.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["字段", "来源表", "含义", "处置", "用途", "缺失/清洗处理", "入库去向"])
        w.writerows(mapping)

    with open(os.path.join(OUT, "clean_report.txt"), "w", encoding="utf-8") as fh:
        for k, v in sorted(stats.items()):
            fh.write(f"{k}: {v}\n")

    print("=== 清洗统计 ===")
    for k, v in sorted(stats.items()):
        print(f"{k}: {v}")
    print("\n抽样科室分布:")
    for dept, rows in sorted(by_dept.items(), key=lambda x: -len(x[1])):
        print(f"  {dept}: 有效 {len(rows)}，抽样 {min(len(rows), SAMPLE_PER_DEPT)}")


if __name__ == "__main__":
    main()
