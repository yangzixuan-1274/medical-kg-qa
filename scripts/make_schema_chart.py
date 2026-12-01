# -*- coding: utf-8 -*-
"""
生成 Schema 示意图（reports/screenshots/08-schema-v1v2.png）
5 类顶点、6 类边，边上标注关系名与实例数（取库内实测）；直观展示 v1（4 类实体间关系）→ v2（补 2 类疾病—疾病关系）的演进。
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_db import TuGraphClient

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(BASE, "reports", "screenshots", "08-schema-v1v2.png")

for name in ("Microsoft YaHei", "SimHei", "SimSun"):
    if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False

COLORS = {
    "Disease": "#2f7ed8",
    "Symptom": "#3aa76d",
    "Drug": "#d9822b",
    "Department": "#8e6cc9",
    "Examination": "#c94f4f",
}

POS = {
    "Disease": (0.50, 0.50),
    "Symptom": (0.13, 0.76),
    "Drug": (0.87, 0.76),
    "Department": (0.13, 0.24),
    "Examination": (0.87, 0.24),
}

V2_RELS = ("HAS_COMPLICATION", "SIMILAR_TO")


def counts():
    c = TuGraphClient()
    c.login()
    out = {}
    for r in c.run_cypher("MATCH ()-[r]->() RETURN type(r) AS t, count(r) AS c", ignore_error=True):
        out[r["t"]] = r["c"]
    vc = {}
    for r in c.run_cypher("MATCH (n) RETURN labels(n) AS l, count(n) AS c", ignore_error=True):
        vc[r["l"].strip("[]")] = r["c"]
    return vc, out


def box(ax, name, count, xy, w=0.20, h=0.11):
    x, y = xy
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle="round,pad=0.012,rounding_size=0.02",
                                linewidth=1.6, edgecolor=COLORS[name], facecolor="white", zorder=3))
    ax.text(x, y + 0.018, name, ha="center", va="center", fontsize=13,
            color=COLORS[name], fontweight="bold", zorder=4)
    ax.text(x, y - 0.028, f"{count} 个", ha="center", va="center", fontsize=9.5, color="#555555", zorder=4)


def arrow(ax, p1, p2, label, count, color, offset=(0, 0.045), dashed=False, new=False):
    a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=16,
                        linewidth=2.0 if new else 1.5,
                        color=color, linestyle="--" if dashed else "-",
                        shrinkA=26, shrinkB=26, zorder=2)
    ax.add_patch(a)
    mx, my = (p1[0] + p2[0]) / 2 + offset[0], (p1[1] + p2[1]) / 2 + offset[1]
    txt = f"{label}\n{count} 条" if count is not None else label
    ax.text(mx, my, txt, ha="center", va="center", fontsize=8.8, color=color,
            bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="none", alpha=0.92), zorder=5)


def main():
    vc, ec = counts()
    fig, ax = plt.subplots(figsize=(11, 6.6), dpi=160)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # 四类跨类型关系
    arrow(ax, POS["Disease"], POS["Symptom"], "HAS_SYMPTOM", ec.get("HAS_SYMPTOM"), "#3aa76d", (0, 0.055))
    arrow(ax, POS["Disease"], POS["Drug"], "USES_DRUG", ec.get("USES_DRUG"), "#d9822b", (0, 0.055))
    arrow(ax, POS["Disease"], POS["Department"], "BELONGS_TO", ec.get("BELONGS_TO"), "#8e6cc9", (0, -0.06))
    arrow(ax, POS["Disease"], POS["Examination"], "REQUIRES_EXAM", ec.get("REQUIRES_EXAM"), "#c94f4f", (0, -0.06))

    # 疾病—疾病关系（v2 新增）：用 ↻ 自环标注，放在 Disease 正上/正下
    x, y = POS["Disease"]
    for rel, sy in zip(V2_RELS, (0.105, -0.105)):
        ax.text(x, sy + y, f"自环 {rel}  {ec.get(rel, 0)} 条", ha="center", va="center",
                fontsize=10, color="#b58900", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.32", fc="#fffdf3", ec="#d4a017",
                          lw=1.2, ls="--", alpha=1.0), zorder=7)

    for name, xy in POS.items():
        box(ax, name, vc.get(name, 0), xy)

    ax.text(0.5, 0.965, "medical_course_2026 Schema（v2）", ha="center", fontsize=15, fontweight="bold")
    ax.text(0.5, 0.925, f"5 类顶点 · 6 类边 · 节点 {sum(vc.values())} · 关系 {sum(ec.values())}",
            ha="center", fontsize=10, color="#555555")
    ax.text(0.02, 0.02,
            "虚线自环为本轮新增：HAS_COMPLICATION（并发症）、SIMILAR_TO（相似/鉴别）；\n"
            "v1 仅有四类「疾病→其他实体」关系，质量评分 R 维因此只有 0.667。",
            ha="left", va="bottom", fontsize=8.8, color="#666666")

    fig.tight_layout()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT, bbox_inches="tight")
    print(f"已生成 → {OUT}")
    print("节点:", vc)
    print("关系:", ec)


if __name__ == "__main__":
    main()
