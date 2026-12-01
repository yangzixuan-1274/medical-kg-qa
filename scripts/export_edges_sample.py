# -*- coding: utf-8 -*-
"""导出可提交的抽取结果样本（仓库内不放大文件，保留可评审的样例）"""
import os
import csv

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(BASE, "data", "processed", "extracted_edges.csv")
DST = os.path.join(BASE, "data", "processed", "extracted_edges_sample.csv")

csv.field_size_limit(2 ** 31 - 1)
N = 300

with open(SRC, encoding="utf-8-sig", newline="") as f:
    r = csv.reader(f)
    header = next(r)
    rows = []
    for i, row in enumerate(r):
        if i >= N:
            break
        rows.append(row)

with open(DST, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(rows)

print(f"样本导出：{len(rows)} 行 → {DST}")
