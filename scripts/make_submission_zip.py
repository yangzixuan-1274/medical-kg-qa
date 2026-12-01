# -*- coding: utf-8 -*-
"""打包可提交的作业仓库 zip（自动排除大文件、原始数据、密钥与缓存）"""
import os
import zipfile

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(os.path.dirname(BASE), "医疗知识图谱对话系统_提交包.zip")

EXCLUDE_DIRS = {"__pycache__", ".venv", "venv", ".git", "data/raw"}
EXCLUDE_FILES = {
    "config/.env",
    "data/processed/qa_clean.csv",
    "data/processed/subset_sample.csv",
    "data/processed/extracted_nodes.csv",
    "data/processed/extracted_edges.csv",
    "medical_kg_qa_submission.zip",
}

count, total = 0, 0
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for root, dirs, files in os.walk(BASE):
        rel_root = os.path.relpath(root, BASE).replace("\\", "/")
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS
                   and not (rel_root == "data" and d == "raw")]
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, BASE).replace("\\", "/")
            if rel in EXCLUDE_FILES or rel.endswith((".pyc", ".log")):
                continue
            if rel.startswith("data/raw/"):
                continue
            z.write(full, rel)
            count += 1
            total += os.path.getsize(full)

print(f"打包 {count} 个文件，原始 {total/1024/1024:.2f} MB → {OUT}")
print(f"压缩后 {os.path.getsize(OUT)/1024/1024:.2f} MB")
