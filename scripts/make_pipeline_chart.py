# -*- coding: utf-8 -*-
"""
生成全流程示意图（reports/screenshots/24-pipeline.png）
八个阶段横向排列，标注各阶段的关键产出，用于说明从原始语料到平台交付的推进顺序。
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(BASE, "reports", "screenshots", "24-pipeline.png")

for name in ("Microsoft YaHei", "SimHei", "SimSun"):
    if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False

STEPS = [
    ("数据获取", "7 个分科 CSV\n799743 条"),
    ("清洗与归并", "丢弃 47828 条\n保留 751915 条"),
    ("词典与 Schema", "252 条词条\n5 类点 6 类边"),
    ("标注与抽检", "40 条金标准\n299 实体 99 关系"),
    ("实体关系抽取", "242 个实体\n9111 条关系"),
    ("疾病关系补全", "候选 256 条\n复核后 115 条"),
    ("融合入库", "251 个节点\n9232 条关系"),
    ("问答与平台", "4 个接口\n4 个面板"),
]

fig, ax = plt.subplots(figsize=(12.4, 3.1))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.axis("off")

n = len(STEPS)
w = 0.100
x0 = 0.012
gap = (0.978 - x0 - n * w) / (n - 1)
y0, h = 0.30, 0.42

for i, (title, detail) in enumerate(STEPS):
    x = x0 + i * (w + gap)
    ax.add_patch(FancyBboxPatch(
        (x, y0), w, h,
        boxstyle="round,pad=0.004,rounding_size=0.012",
        linewidth=1.0, edgecolor="#8fa8c8", facecolor="#f2f6fb",
    ))
    ax.text(x + w / 2, y0 + h - 0.10, f"{i + 1}", ha="center", va="center",
            fontsize=10, color="#2f7ed8", fontweight="bold")
    ax.text(x + w / 2, y0 + h - 0.22, title, ha="center", va="center",
            fontsize=9.5, color="#1d2b3a")
    ax.text(x + w / 2, y0 + 0.09, detail, ha="center", va="center",
            fontsize=7.2, color="#5b6b7c", linespacing=1.5)

    if i < n - 1:
        ax.add_patch(FancyArrowPatch(
            (x + w + 0.004, y0 + h / 2), (x + w + gap - 0.004, y0 + h / 2),
            arrowstyle="-|>", mutation_scale=11, linewidth=1.1, color="#7f97b5",
        ))

ax.text(0, 0.94, "从原始语料到问答平台的处理链路", fontsize=12, color="#1d2b3a")
ax.text(0, 0.12, "各阶段产物均随仓库提交，可按 2.1 至 5 章的顺序逐段复核；箭头表示数据与证据的传递方向。",
        fontsize=7.6, color="#6b7a8a")

plt.tight_layout()
plt.savefig(OUT, dpi=300, bbox_inches="tight", facecolor="white")
print("saved:", OUT)
