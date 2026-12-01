# -*- coding: utf-8 -*-
"""生成 07 金标准样例、11 P/R/F1 对照、12 错误明细分布 三张报告配图"""
import os
import csv
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SHOT = os.path.join(BASE, "reports", "screenshots")
EVA = os.path.join(BASE, "evaluation")
ANN = os.path.join(BASE, "data", "annotation")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
csv.field_size_limit(2 ** 31 - 1)


def chart_metrics():
    rows = list(csv.DictReader(open(os.path.join(EVA, "ner_metrics.csv"), encoding="utf-8-sig")))
    rows += list(csv.DictReader(open(os.path.join(EVA, "re_metrics.csv"), encoding="utf-8-sig")))
    m = {(r["method"], r["task"]): r for r in rows}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4))
    colors = {"P": "#2e7d32", "R": "#1565c0", "F1": "#c62828"}
    for ax, task in zip(axes, ("NER", "RE")):
        labels, xs = [], []
        for i, method in enumerate(("rule", "llm")):
            r = m[(method, task)]
            labels.append("规则法" if method == "rule" else "大模型法")
            xs.append(i)
            for j, k in enumerate(("P", "R", "F1")):
                v = float(r[k])
                bar = ax.bar(i + (j - 1) * 0.26, v, width=0.24, color=colors[k],
                             label=k if i == 0 else None)
                ax.text(i + (j - 1) * 0.26, v + 0.02, f"{v:.3f}", ha="center", fontsize=9)
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=12)
        ax.set_ylim(0, 1.12)
        ax.set_ylabel("指标值", fontsize=11)
        ax.set_title(f"{task}（40 条金标准，micro 汇总）", fontsize=13)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.legend(fontsize=10)
    fig.suptitle("规则法 vs 大模型法：实体/关系抽取 P / R / F1", fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    p = os.path.join(SHOT, "11-ner-re-metrics.png")
    fig.savefig(p, dpi=160)
    plt.close(fig)
    print("→", p)
    for k, r in m.items():
        print("  ", k, "P", r["P"], "R", r["R"], "F1", r["F1"])


def chart_errors():
    rows = list(csv.DictReader(open(os.path.join(EVA, "evaluation_errors.csv"), encoding="utf-8-sig")))
    data = {}
    for method in ("rule", "llm"):
        for task in ("NER", "RE"):
            data[(method, task)] = {
                "FP": sum(1 for r in rows if r["method"] == method and r["task"] == task and r["error"].startswith("FP")),
                "FN": sum(1 for r in rows if r["method"] == method and r["task"] == task and r["error"].startswith("FN")),
            }
    labels = ["规则法-NER", "规则法-RE", "大模型法-NER", "大模型法-RE"]
    keys = [("rule", "NER"), ("rule", "RE"), ("llm", "NER"), ("llm", "RE")]
    fp = [data[k]["FP"] for k in keys]
    fn = [data[k]["FN"] for k in keys]

    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    x = range(len(labels))
    b1 = ax.bar(x, fn, color="#ef6c00", label="FN 漏抽")
    b2 = ax.bar(x, fp, bottom=fn, color="#5e35b1", label="FP 误抽")
    for i, (a, b) in enumerate(zip(fn, fp)):
        ax.text(i, a / 2, str(a), ha="center", color="white", fontsize=11)
        ax.text(i, a + b / 2, str(b), ha="center", color="white", fontsize=11)
        ax.text(i, a + b + 6, str(a + b), ha="center", fontsize=10)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=11)
    ax.set_ylabel("错误条数", fontsize=11)
    ax.set_title("漏抽（FN）与误抽（FP）分布：规则法 vs 大模型法", fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    p = os.path.join(SHOT, "12-errors.png")
    fig.savefig(p, dpi=160)
    plt.close(fig)
    print("→", p, fn, fp)


def chart_gold():
    gold = {r["qa_id"]: r for r in csv.DictReader(open(os.path.join(ANN, "annotation_gold.csv"), encoding="utf-8-sig"))}
    draft = {r["qa_id"]: r for r in csv.DictReader(open(os.path.join(ANN, "annotation_draft.csv"), encoding="utf-8-sig"))}
    ch = list(csv.DictReader(open(os.path.join(ANN, "annotation_gold_changes.csv"), encoding="utf-8-sig")))

    text = []
    stat = []
    picks = ["Q00001", "Q00002", "Q00013", "Q00028", "Q00031"]
    for qid in picks:
        g = gold[qid]
        rels = json.loads(g["relations"])
        ents = json.loads(g["entities"])
        stat.append([qid, draft[qid]["question"][:22], str(len(ents)), str(len(rels))])

    fig = plt.figure(figsize=(13, 7.6))
    ax = fig.add_axes([0.04, 0.52, 0.92, 0.30])
    ax.axis("off")
    tbl = ax.table(cellText=stat,
                   colLabels=["qa_id", "问题（截断）", "金标准实体数", "金标准关系数"],
                   loc="center", cellLoc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(11)
    tbl.scale(1, 1.9)
    for j in range(4):
        tbl[0, j].set_facecolor("#1565c0")
        tbl[0, j].set_text_props(color="white", weight="bold")

    # 示例：Q00001 的金标准标注片段
    g1 = json.loads(gold["Q00001"]["relations"])
    e1 = json.loads(gold["Q00001"]["entities"])
    ent_line = "、".join(f"{x['text']}({x['type']})" for x in e1[:6])
    rel_lines = [f"{r['head']} -[{r['rel']}]-> {r['tail']}" for r in g1[:4]]
    demo = (
        "标注示例 · Q00001「这是肛门湿疹吗?」\n"
        f"实体：{ent_line} …（共 {len(e1)} 个）\n"
        "关系：" + "；".join(rel_lines) + f" …（共 {len(g1)} 条）\n"
        "证据：以瘙痒、有分泌物渗出、皮疹呈多形性、易复发为主要特点"
    )
    fig.text(0.5, 0.36, demo, ha="center", va="center", fontsize=10.5, linespacing=1.9,
             family="Microsoft YaHei",
             bbox=dict(boxstyle="round,pad=0.7", facecolor="#f4f7fb", edgecolor="#90caf9"))

    n_e = sum(len(json.loads(g["entities"])) for g in gold.values())
    n_r = sum(len(json.loads(g["relations"])) for g in gold.values())
    fig.text(0.5, 0.93, "金标准标注（40 条 · 人工按规范审改）", ha="center", fontsize=16, weight="bold")
    fig.text(0.5, 0.875, f"实体 {n_e} 个 · 关系 {n_r} 条 · 审改剔除共现误标 {len(ch)} 项", ha="center", fontsize=12)
    fig.text(0.5, 0.04,
             "审改规则：①关系 head 必须是本条问答的主疾病（剔除并列鉴别疾病被当成主体的共现误标）；"
             "②过长的细碎描述不作实体；③证据含否定的不标正向关系。",
             ha="center", fontsize=10, color="#444")
    p = os.path.join(SHOT, "07-gold-standard.png")
    fig.savefig(p, dpi=160)
    plt.close(fig)
    print("→", p)


def chart_llm_sample():
    samples = json.load(open(os.path.join(EVA, "llm_extract_sample.json"), encoding="utf-8"))
    fig = plt.figure(figsize=(13, 8.2))
    fig.text(0.5, 0.955, "大模型抽取样例（Prompt 约束 JSON 输出，Python 侧校验归一）",
             ha="center", fontsize=15.5, weight="bold")
    fig.text(0.5, 0.915, "模型只产出候选，字段校验与标准化入库由脚本完成；模型不直接写库",
             ha="center", fontsize=11, color="#555")

    y = 0.845
    for i, s in enumerate(samples):
        ents = "、".join(f"{e['text']}→{e['standard_name']}({e['type']})" if e["text"] != e["standard_name"]
                        else f"{e['text']}({e['type']})" for e in s["entities"])
        rels = "\n".join(f"{r['head']} -[{r['rel']}]-> {r['tail']}（{r['scope']}）" for r in s["relations"])
        box = (f"样例 {i+1}　原文：{s['text']}\n"
               f"实体：{ents}\n"
               f"关系：{rels}")
        fig.text(0.055, y, box, ha="left", va="top", fontsize=10, linespacing=1.8,
                 bbox=dict(boxstyle="round,pad=0.6", facecolor="#f7f9fc", edgecolor="#a5c9ea"))
        y -= 0.265
    fig.text(0.5, 0.035,
             "对照：规则法靠词典最长匹配，词典未收录即漏（如「胃食管反流病」）；大模型能利用上下文识别未登录词并判否定/情境。",
             ha="center", fontsize=10, color="#444")
    p = os.path.join(SHOT, "10-llm-extract.png")
    fig.savefig(p, dpi=160)
    plt.close(fig)
    print("→", p)


if __name__ == "__main__":
    chart_gold()
    chart_llm_sample()
    chart_metrics()
    chart_errors()
