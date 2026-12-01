# -*- coding: utf-8 -*-
"""
生成六维质量评分图（reports/screenshots/14-quality-score.png）
数据来源：evaluation/quality_score.csv；同时画出「补疾病间关系前 / 后」两根柱，直观体现 R 维与总分变化。
"""
import os
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
QCSV = os.path.join(BASE, "evaluation", "quality_score.csv")
OUT = os.path.join(BASE, "reports", "screenshots", "14-quality-score.png")

# 中文字体：Windows 常见字体逐个尝试
for name in ("Microsoft YaHei", "SimHei", "SimSun"):
    if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False


def read_scores():
    with open(QCSV, encoding="utf-8-sig") as f:
        r = list(csv.DictReader(f))[0]
    return r


def main():
    r = read_scores()
    dims = [("S", "结构"), ("C", "证据"), ("N", "规范"), ("R", "关系"), ("T", "溯源"), ("V", "覆盖")]
    after = [float(r[k]) for k, _ in dims]
    # 补关系前：仅有 R 维不同（0.667），其余同口径
    before = list(after)
    before[3] = 0.667

    labels = [f"{k}\n{name}" for k, name in dims]
    x = range(len(dims))

    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
    w = 0.36
    b1 = ax.bar([i - w / 2 for i in x], before, w, label="补充疾病间关系前", color="#9fb3c8")
    b2 = ax.bar([i + w / 2 for i in x], after, w, label="补充后（最终）", color="#2f7ed8")

    for bars in (b1, b2):
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h + 0.02, f"{h:.3f}",
                    ha="center", va="bottom", fontsize=9)

    ax.set_ylim(0, 1.18)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("维度得分（0–1）", fontsize=11)
    ax.set_title(f"医疗知识图谱六维质量评分（Q = 0.917 → {float(r['Q']):.3f}）", fontsize=13, pad=12)
    ax.axhline(1.0, color="#cccccc", ls="--", lw=1)
    ax.legend(loc="lower right", frameon=False, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)

    fig.text(0.5, 0.005,
             "注：S/V 采用基础达标阈值（三元组≥50、疾病≥20），规模早已饱和；该评分反映结构完整性，不反映语义正确性。",
             ha="center", fontsize=8.5, color="#666666")

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT)
    print(f"已生成 → {OUT}")
    print(f"三元组 {r.get('n_triples')}，Q = {r['Q']}")


if __name__ == "__main__":
    main()
