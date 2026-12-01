# 实验3 · 医疗知识图谱对话系统

按课件《专业综合实践-实验3-医疗知识图谱对话系统》实现。数据用天池中文医疗对话数据集，全量 75.2 万条问答，最终建成 251 个节点、9232 条关系的 TuGraph 图谱，配一个可以做 Text2Cypher 问答的可视化平台。

## 评分点与交付物对照

| 评分模块 | 完成情况 | 报告位置 | 证据 |
|---|---|---|---|
| 一、环境部署 | Docker 起 TuGraph，Python REST 客户端连通，Web 界面可登录 | 第 1 章 | `screenshots/01`–`03` |
| 二、图谱构建 | 清洗 75.2 万条 → 词典 252 条 → 规则全量抽取 → 入库 251 节点 / 9232 关系 → 六维评分 Q=1.000 | 第 2 章 | `screenshots/04`–`14`、`evaluation/` |
| 三、基础 Text2Cypher | Schema 感知 Prompt + 只读校验 + 7 条问答演示（含 2 条正确拒答） | 第 3 章 | `screenshots/15`–`16`、`evaluation/detail_text2cypher.csv` |
| 四、功能测试与对比 | 6 条测试集，5 个变体消融；40 条金标准算规则法与大模型法的 P/R/F1 | 第 4 章、2.5 节 | `screenshots/11`、`12`、`17`、`evaluation/` |
| 五、报告与提交 | 实验报告（md + docx，21 张截图）、README、完整可复现代码 | 全文 | `reports/` |

## 目录结构

```
medical_kg_qa/
├── requirements.txt        # 依赖清单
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
    ├── 截图清单.md
    └── screenshots/        # 21 项截图与命令输出
```

## 建议运行顺序（对应完成清单）

1. 环境部署：启动 TuGraph → 连接测试 → 初始化 Schema → 导入演示 → 验证
2. 数据：中文医疗对话数据集（GB18030）→ 字段盘点 → 清洗（空值/重复/科室归并）→ 全量保留 → 保留 answer 字段溯源
3. 建模：Schema v1（5 节点 4 关系）→ 人工标注 40 条 → Schema v2（补疾病间关系）
4. 抽取：规则法 / 大模型法 NER+RE → 多轮评测 P/R/F1 → 融合 → 质量评分 → 入库
5. Text2Cypher：配置 API → Prompt 注入 Schema → 生成与只读校验 → 执行 → 自然语言回答
6. 测试：Schema 感知对比、基线对比、消融实验、错误分析
7. 可视化：FastAPI + Cytoscape 单页（图谱/问答/Schema/评测）
8. 报告：截图 + 文字说明，GitHub 提交

## 脚本与产物对照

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
| 入库 | `scripts/init_schema.py`、`import_demo.py`、`verify_graph.py` | TuGraph 教学图 |
| 质量 | `scripts/quality_score.py` | 六维质量评分 |
| Text2Cypher | `prompts/text2cypher_prompt.txt`、`scripts/cypher_guard.py`、`text2cypher.py` | 只读 Cypher + 答案证据 |
| 实验 | `evaluation/test_set.csv`、`scripts/run_experiments.py` | `experiment_results.csv` |
| 平台 | `backend/main.py`、`backend/index.html` | `http://127.0.0.1:8000/` |

## 当前状态

- 已完成并实测通过：TuGraph 容器与 Python 连接；对话数据集清洗（799743 → 有效全量 751915）；词典扩充 252 条目；全量语料规则批量抽取 242 实体 / 9111 关系；**入库验收 251 节点、9232 关系，证据与 qa_id 零缺失**；基线问答在 6 条测试集上 Cypher 合法率 1.0、答案命中率 1.0；六维质量评分 Q=1.000（`evaluation/quality_score.csv`）；FastAPI 后端与可视化单页（`/api/graph` 全量返回）；
- 疾病间关系补充：`disease_relations.py` 全量扫描产出 256 条候选（并发症 114 / 相似 142），按 support≥2 入库 174 条，再经逐条人工抽检剔除 59 条，最终保留 **HAS_COMPLICATION 57、SIMILAR_TO 58**；抽检结论留痕于 `evaluation/disease_relations_review.csv`（keep/drop）；补齐后「肝硬化有哪些并发症」实测返回 6 条并带 qa_id 溯源；
- 大模型链路：已按 OpenAI 兼容协议接入 DeepSeek 网关（`config/.env` 配置 `LLM_PROVIDER` / `LLM_BASE_URL` / `LLM_MODEL`，可切换通义千问）；Text2Cypher 在测试集实测合法率 1.0、命中率 1.0，`no_schema` 命中率 0.5，逐条明细见 `evaluation/detail_*.csv`；抽取小样落 `evaluation/llm_extract_sample.json`；
- 金标准与评测：40 条（四类各 10 条）经「规则 + 大模型双路预标注 → 按规范审改」定稿为 `data/annotation/annotation_gold.csv`（实体 299、关系 99），剔除 132 项共现误标留痕 `annotation_gold_changes.csv`；`scripts/run_full_eval.py` 实测 **规则法 NER F1 0.428 / RE 0.195，大模型法 NER F1 0.938 / RE 0.600**，明细 `evaluation/ner_metrics.csv`、`re_metrics.csv`、`evaluation_errors.csv`（515 行）；
- 报告产物：`reports/实验报告.md`（主文档）、`reports/实验报告.docx`（Word 版）、`reports/截图清单.md`，21 张配图与命令输出存 `reports/screenshots/`（07/08/10/11/12/14 由脚本生成，其余为页面实拍或命令输出）；
- 待办：提交 GitHub 并在学习通填写仓库链接。

## 数据复现与提交说明

- 原始对话数据集体积较大且为第三方数据，`data/raw/`、`qa_clean.csv`（521 MB）、`subset_sample.csv`、`extracted_nodes.csv`、`extracted_edges.csv` 等可再生大文件已在 `.gitignore` 中排除；仓库内以 `data/processed/extracted_edges_sample.csv`（300 行）保留抽取结果样例。
- 复现链路：`clean_dialogue.py`（清洗）→ `mine_candidates.py` + `expand_dict.py`（词典）→ `batch_extract.py`（NER/RE 抽取）→ `import_demo.py` + `import_batch.py`（入库）→ `disease_relations.py` + `rebuild_disease_relations.py`（疾病间关系补充与降噪）→ `verify_graph.py`（验收）→ `preannotate.py` + `refine_gold.py` + `run_full_eval.py`（金标准与评测）→ `quality_score.py`（质量评分）。
- `config/.env` 不入库；仓库仅保留 `.env.example`，大模型 Key 由使用者本地填写。
- 提交包：`scripts/make_submission_zip.py` 生成 `medical_kg_qa_submission.zip`（约 2.6 MB，仅含代码、报告、截图与标注/评测结果）。

## 关键约定（对应老师强调点）

- **名词入节点，动词入关系**：疾病/症状/药物/检查/科室为节点；有症状/用药/属科室/需检查/并发症等为关系。
- **answer 字段**：答案正文既作为入库的答案来源，也作为关系证据；问题问法不作为医学事实。
- **证据与范围**：每条三元组保留 qa_id、原文、证据片段；情境性建议标记 `case_specific`，不上升为普遍结论。
- **只读安全**：Text2Cypher 生成的语句必须是只读查询，禁止写/删/改。
