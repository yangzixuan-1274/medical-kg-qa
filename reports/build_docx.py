# -*- coding: utf-8 -*-
"""把技术报告 Markdown 导出为 Word .docx（python-docx）。
- 标题层级、段落、表格、代码块、项目符号按 Markdown 结构渲染；
- screenshots/ 下有效 PNG 按报告引用插入；命令输出 .txt 以代码块呈现。
"""
import os
import re
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
OUTER = os.path.abspath(os.path.join(BASE, "..", ".."))
MD = os.path.join(OUTER, "医疗知识图谱问答系统.md")
SHOT = os.path.join(BASE, "screenshots")
OUT = os.environ.get("DOCX_OUT") or os.path.join(OUTER, "医疗知识图谱问答系统.docx")

CN_FONT = "宋体"
CN_HEI = "黑体"


def set_run_font(run, size=10.5, bold=False, cn=CN_FONT, color=None, mono=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    if mono:
        run.font.name = "Consolas"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    else:
        run.font.name = cn
        run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)
    if color:
        run.font.color.rgb = RGBColor(*color)


def add_inline(paragraph, text, base_size=10.5, base_bold=False):
    """处理 **粗体** 行内标记。"""
    parts = re.split(r"(\*\*.+?\*\*)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = paragraph.add_run(part[2:-2])
            set_run_font(r, base_size, True)
        else:
            r = paragraph.add_run(part)
            set_run_font(r, base_size, base_bold)


def add_code_block(doc, lines):
    for line in lines:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        r = p.add_run(line if line else " ")
        set_run_font(r, 9, mono=True)


def add_table(doc, rows):
    if not rows:
        return
    ncol = max(len(r) for r in rows)
    table = doc.add_table(rows=0, cols=ncol)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for ri, row in enumerate(rows):
        cells = table.add_row().cells
        for ci in range(ncol):
            text = row[ci] if ci < len(row) else ""
            cell = cells[ci]
            cell.text = ""
            p = cell.paragraphs[0]
            add_inline(p, text, base_size=9, base_bold=(ri == 0))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def parse_table(lines, i):
    rows = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        raw = lines[i].strip().strip("|")
        cells = [c.strip() for c in raw.split("|")]
        rows.append(cells)
        i += 1
    # 去掉分隔行（---）
    rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c or "---") for c in r)]
    return rows, i


def insert_image_if_ref(doc, text):
    m = re.search(r"`(\d{2}-[A-Za-z0-9_-]+\.png)`", text)
    if not m:
        return
    fname = m.group(1)
    path = os.path.join(SHOT, fname)
    if os.path.exists(path):
        try:
            doc.add_picture(path, width=Inches(5.8))
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = cap.add_run(fname)
            set_run_font(r, 9, cn=CN_HEI)
        except Exception as e:
            p = doc.add_paragraph()
            r = p.add_run(f"[图片插入失败: {fname}: {e}]")
            set_run_font(r, 9)


def main():
    with open(MD, encoding="utf-8") as f:
        lines = f.read().splitlines()

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = CN_FONT
    style.element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)
    style.font.size = Pt(10.5)

    i = 0
    in_code = False
    code_buf = []
    while i < len(lines):
        line = lines[i]

        if line.strip().startswith("```"):
            if in_code:
                add_code_block(doc, code_buf)
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # 独立图片段落：![说明](screenshots/xx.png)
        m_img = re.fullmatch(r"!\[(.*?)\]\(([^)]*screenshots/[^)]+)\)", stripped)
        if m_img:
            alt, fname = m_img.group(1), os.path.basename(m_img.group(2))
            path = os.path.join(SHOT, fname)
            if os.path.exists(path):
                try:
                    doc.add_picture(path, width=Inches(5.8))
                    cap = doc.add_paragraph()
                    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    r = cap.add_run(alt or fname)
                    set_run_font(r, 9, cn=CN_HEI)
                except Exception as e:
                    p = doc.add_paragraph()
                    r = p.add_run(f"[图片插入失败: {fname}: {e}]")
                    set_run_font(r, 9)
            i += 1
            continue

        # 表格
        if stripped.startswith("|"):
            rows, i = parse_table(lines, i)
            add_table(doc, rows)
            continue

        # 标题
        if stripped.startswith("#"):
            level = len(re.match(r"#+", stripped).group())
            text = stripped.lstrip("#").strip()
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8 if level > 1 else 12)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(text)
            set_run_font(r, 16 - level * 1.5, True, cn=CN_HEI)
            i += 1
            continue

        # 引用
        if stripped.startswith(">"):
            text = stripped.lstrip(">").strip()
            p = doc.add_paragraph()
            add_inline(p, text, base_size=9.5)
            for r in p.runs:
                r.font.italic = True
            i += 1
            continue

        # 分隔线
        if re.fullmatch(r"-{3,}", stripped):
            i += 1
            continue

        # 列表
        m_ul = re.match(r"[-*]\s+(.*)", stripped)
        m_ol = re.match(r"\d+\.\s+(.*)", stripped)
        if m_ul or m_ol:
            text = (m_ul or m_ol).group(1)
            p = doc.add_paragraph(style="List Bullet")
            add_inline(p, text)
            insert_image_if_ref(doc, text)
            i += 1
            continue

        # 普通段落
        p = doc.add_paragraph()
        add_inline(p, stripped)
        insert_image_if_ref(doc, stripped)
        i += 1

    doc.save(OUT)
    print("saved:", OUT)


if __name__ == "__main__":
    main()
