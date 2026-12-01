# 医疗知识图谱对话系统

数据用天池中文医疗对话数据集，全量 75.2 万条问答，最终建成 251 个节点、9232 条关系的 TuGraph 图谱，配一个可以做 Text2Cypher 问答的可视化平台。

仓库分四块：`scripts/` 是清洗、抽取、入库、评测的全套流水线；`schema/` 与 `prompts/` 放建模定义和各类 Prompt 模板；`evaluation/` 存测试集、指标和抽检记录；`backend/` 是 FastAPI 接口加单页前端。实现过程、数据和结论都写在 `reports/实验报告.md`（另附 Word 版），配图在 `reports/screenshots/`。

## 目录结构

```
medical_kg_qa/
├── requirements.txt        # 依赖
├── config/
│   └── .env.example        # 大模型配置模板（真实 Key 不入库）
├── data/
│   ├── raw/                # 原始 CSV（不入库，见 .gitignore）
│   ├── processed/          # 词典、抽取结果、字段映射；qa_clean 等大文件不入库
│   └── annotation/         # 标注规范、40 条草稿与金标准
├── schema/                 # Schema v1 / v2 定义与演进说明
├── scripts/                # 清洗、抽取、入库、评测、出图全链路脚本
├── prompts/                # NER / RE / Text2Cypher 的 Prompt 模板
├── evaluation/             # 测试集、P/R/F1、基线与消融、质量评分、关系抽检
├── backend/                # FastAPI 接口与单页前端
└── reports/
    ├── 实验报告.md / .docx
    ├── 配图索引.md
    └── screenshots/        # 21 项截图与命令输出
```

## 运行流程

1. 环境部署：启动 TuGraph → 连接测试 → 初始化 Schema → 导入基础样例 → 验证
2. 数据：中文医疗对话数据集（GB18030）→ 字段盘点 → 清洗（空值/重复/科室归并）→ 全量保留 → 保留 answer 字段溯源
3. 建模：Schema v1（5 节点 4 关系）→ 人工标注 40 条 → Schema v2（补疾病间关系）
4. 抽取：规则法 / 大模型法 NER+RE → 多轮评测 P/R/F1 → 融合 → 质量评分 → 入库
5. Text2Cypher：配置 API → Prompt 注入 Schema → 生成与只读校验 → 执行 → 自然语言回答
6. 测试：Schema 感知对比、基线对比、消融实验、错误分析
7. 可视化：FastAPI + Cytoscape 单页（图谱/问答/Schema/评测）
8. 报告：截图 + 文字说明，GitHub 提交

## 脚本与产物

| 阶段 | 脚本 / 文件 | 产物 |
|---|---|---|
| 盘点 | `scripts/inspect_data.py` | 缺失/重复/分布统计 |
| 清洗 | `scripts/clean_dialogue.py` | `processed/qa_clean.csv`、`field_mapping.csv`、`clean_report.txt` |
| 子集 | `scripts/select_subset.py` | `annotation/annotation_template.csv`（40 条） |
| 标注 | `data/annotation/annotation_guide.md` | 金标准另存 `annotation_gold.csv` |
| 规则抽取 | `scripts/rule_ner.py`、`rule_re.py`、`batch_extract.py` | `extracted_nodes.csv`、`extracted_edges.csv` |
| 批量入库 | `scripts/import_batch.py` | 批量节点/关系写入 TuGraph |
| 大模型抽取 | `scripts/llm_client.py`、`llm_extract.py` | 同上结构；小样落 `evaluation/llm_extract_sample.json` |
| 评测 | `scripts/refine_gold.py`、`run_full_eval.py` | `annotation_gold.csv` → `ner_metrics.csv`、`re_metrics.csv`、`evaluation_errors.csv` |
| 入库 | `scripts/init_schema.py`、`import_demo.py`、`verify_graph.py` | TuGraph 图谱 |
| 质量 | `scripts/quality_score.py` | 六维质量评分 |
| Text2Cypher | `prompts/text2cypher_prompt.txt`、`scripts/cypher_guard.py`、`text2cypher.py` | 只读 Cypher + 答案证据 |
| 评测 | `evaluation/test_set.csv`、`scripts/run_experiments.py` | `experiment_results.csv` |
| 平台 | `backend/main.py`、`backend/index.html` | `http://127.0.0.1:8000/` |

## 现在的样子

容器 `tugraph_demo` 常驻，Python 侧 REST 连接正常。清洗后的 751915 条全量语料跑完了规则抽取，词典 252 条，得到 242 个实体、9111 条关系；疾病间关系另补了一轮，256 条候选按 support≥2 入库 174 条，逐条核证据后留下 115 条（并发症 57、相似 58），抽检结论留在 `evaluation/disease_relations_review.csv`。库内最终 251 个节点、9232 条关系，证据和 qa_id 都没有缺失，六维质量评分 1.0。问「肝硬化有哪些并发症」能返回 6 条并带上溯源信息。

大模型走 OpenAI 兼容协议接的 DeepSeek 网关，`config/.env` 里换 `LLM_PROVIDER` / `LLM_BASE_URL` / `LLM_MODEL` 就能切到通义千问。6 条测试集上 Cypher 合法率和答案命中率都是 1.0，去掉 Schema 的 `no_schema` 变体命中率掉到 0.5，逐条明细在 `evaluation/detail_*.csv`。

40 条金标准（四类各 10 条）由规则和大模型双路预标注、再按规范审改定稿，得到 299 个实体、99 条关系，剔除的 132 项共现误标记在 `annotation_gold_changes.csv`。评测下来规则法 NER F1 0.428、RE 0.195，大模型法 NER F1 0.938、RE 0.600，515 行错误明细可以直接翻开看。

报告主文档是 `reports/实验报告.md`，另导了 Word 版；21 张配图和命令输出在 `reports/screenshots/`。

## 数据与复现

- 原始对话数据集体积较大且为第三方数据，`data/raw/`、`qa_clean.csv`（521 MB）、`subset_sample.csv`、`extracted_nodes.csv`、`extracted_edges.csv` 等可再生大文件已在 `.gitignore` 中排除；仓库内以 `data/processed/extracted_edges_sample.csv`（300 行）保留抽取结果样例。
- 复现链路：`clean_dialogue.py`（清洗）→ `mine_candidates.py` + `expand_dict.py`（词典）→ `batch_extract.py`（NER/RE 抽取）→ `import_demo.py` + `import_batch.py`（入库）→ `disease_relations.py` + `rebuild_disease_relations.py`（疾病间关系补充与降噪）→ `verify_graph.py`（入库回查）→ `preannotate.py` + `refine_gold.py` + `run_full_eval.py`（金标准与评测）→ `quality_score.py`（质量评分）。
- `config/.env` 不入库；仓库仅保留 `.env.example`，大模型 Key 本地填写。

## 关键约定

- **名词入节点，动词入关系**：疾病/症状/药物/检查/科室为节点；有症状/用药/属科室/需检查/并发症等为关系。
- **answer 字段**：答案正文既作为入库的答案来源，也作为关系证据；问题问法不作为医学事实。
- **证据与范围**：每条三元组保留 qa_id、原文、证据片段；情境性建议标记 `case_specific`，不上升为普遍结论。
- **只读安全**：Text2Cypher 生成的语句必须是只读查询，禁止写/删/改。
