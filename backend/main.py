# -*- coding: utf-8 -*-
"""
FastAPI 后端，提供图谱、问答、Schema 和评测四组接口
接口：
  GET  /              可视化单页
  GET  /api/graph     图谱节点与边（力导向图）
  POST /api/ask       自然语言问答 → Cypher → 答案 + 证据
  GET  /api/schema    节点/关系定义
  GET  /api/evaluation 评测指标与对照结果

启动：cd backend && python -m uvicorn main:app --host 127.0.0.1 --port 8000
"""
import os
import sys
import json
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from graph_db import TuGraphClient  # noqa: E402
from text2cypher import answer as llm_answer  # noqa: E402
from baseline_qa import ask as baseline_ask  # noqa: E402

BASE = os.path.join(os.path.dirname(__file__), "..")
app = FastAPI(title="医疗知识图谱问答系统")
app.mount("/static", StaticFiles(directory=os.path.join(BASE, "backend", "static")), name="static")


class AskReq(BaseModel):
    question: str


@app.get("/api/schema")
def get_schema():
    return {
        "nodes": [
            {"label": "Disease", "name": "疾病", "color": "#d9534f"},
            {"label": "Symptom", "name": "症状", "color": "#f0ad4e"},
            {"label": "Drug", "name": "药品", "color": "#5cb85c"},
            {"label": "Department", "name": "科室", "color": "#5bc0de"},
            {"label": "Examination", "name": "检查", "color": "#9b7bbf"},
        ],
        "relations": [
            {"rel": "HAS_SYMPTOM", "desc": "疾病有症状"},
            {"rel": "USES_DRUG", "desc": "疾病使用药物"},
            {"rel": "BELONGS_TO", "desc": "疾病属科室"},
            {"rel": "REQUIRES_EXAM", "desc": "疾病需检查"},
            {"rel": "HAS_COMPLICATION", "desc": "并发症"},
            {"rel": "SIMILAR_TO", "desc": "相似/鉴别"},
        ],
    }


@app.get("/api/graph")
def graph(limit: int = 2000):
    try:
        client = TuGraphClient()
        client.login()
        return client.export_graph(limit=limit)
    except Exception as e:
        # 数据库未就绪时返回空结构 + 提示，前端可展示占位
        return {"nodes": [], "edges": [], "message": f"图谱暂不可用：{e}"}


@app.post("/api/ask")
def ask(req: AskReq):
    # 优先大模型 Text2Cypher；未配置 Key 或生成失败时回退模板基线，保证链路可用
    result = llm_answer(req.question)
    if result.get("message", "").startswith("大模型未配置"):
        result = baseline_ask(req.question)
    return result


@app.get("/api/evaluation")
def evaluation():
    """读取 evaluation 目录下的指标表，供平台展示。"""
    eva = os.path.join(BASE, "evaluation")
    out = {"ner": [], "re": [], "errors": [], "experiments": []}
    for key, fname in [("ner", "ner_metrics.csv"), ("re", "re_metrics.csv")]:
        path = os.path.join(eva, fname)
        alt = os.path.join(eva, fname.replace("ner_", "entity_").replace("re_", "relation_"))
        if not os.path.exists(path):
            path = alt
        if os.path.exists(path):
            import pandas as pd
            out[key] = pd.read_csv(path).fillna("").to_dict("records")
    err_path = os.path.join(eva, "evaluation_errors.csv")
    if os.path.exists(err_path):
        import pandas as pd
        out["errors"] = pd.read_csv(err_path).fillna("").to_dict("records")[:50]
    exp_path = os.path.join(eva, "experiment_results.csv")
    if os.path.exists(exp_path):
        import pandas as pd
        out["experiments"] = pd.read_csv(exp_path).fillna("").to_dict("records")
    return out


@app.get("/")
def index():
    page = os.path.join(BASE, "backend", "index.html")
    return FileResponse(page)
