# -*- coding: utf-8 -*-
"""
阶段2 · 数据盘点（不修改原始数据）
输入：中文医疗对话数据集各分科 CSV（GB18030，字段 department,title,ask,answer）。
输出：各字段缺失/空串、原始科室标签数、答案长度分布、分科文件行数，作为清洗规则依据。
"""
import os
import glob
import csv
import collections

BASE = os.path.join(os.path.dirname(__file__), "..")
SRC_ROOT = r"C:\Users\DELL\Desktop\专业综合实践\3\Chinese Medical Dialogue Dataset 中文医疗对话数据集\chinese medical dialogue_datasets"

csv.field_size_limit(2 ** 31 - 1)


def main():
    files = sorted(glob.glob(os.path.join(SRC_ROOT, "**", "*.csv"), recursive=True))
    n = 0
    missing = collections.Counter()
    raw_depts = collections.Counter()
    ans_lens = []
    per_file = collections.Counter()
    cols = None

    for f in files:
        with open(f, encoding="gb18030", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            cols = reader.fieldnames
            for row in reader:
                n += 1
                per_file[os.path.basename(f)] += 1
                for k in ("department", "title", "ask", "answer"):
                    v = (row.get(k) or "").strip()
                    if not v:
                        missing[k] += 1
                raw_depts[(row.get("department") or "").strip()] += 1
                ans_lens.append(len((row.get("answer") or "").strip()))

    print("=== 对话数据集原始盘点 ===")
    print("分科文件数:", len(files))
    print("总行数:", n)
    print("字段:", cols)
    print("缺失/空串计数:")
    for k in ("department", "title", "ask", "answer"):
        print(f"  {k}: {missing[k]}")
    print("原始科室标签数:", len(raw_depts))
    ans_lens.sort()
    if ans_lens:
        print("答案字符长度: 中位", ans_lens[len(ans_lens) // 2],
              " 均值", round(sum(ans_lens) / len(ans_lens), 1),
              " 最短", ans_lens[0], " 最长", ans_lens[-1])
    print("分科文件行数:")
    for name, cnt in per_file.most_common():
        print(f"  {name}: {cnt}")
    print("原始科室 Top10:")
    for dep, cnt in raw_depts.most_common(10):
        print(f"  {dep or '(空)'}: {cnt}")


if __name__ == "__main__":
    main()
