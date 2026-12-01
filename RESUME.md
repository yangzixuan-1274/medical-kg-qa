# 续做说明（暂停后如何继续）

> 本文件记录当前进度、启动命令与剩余待办。代码、数据、报告与大模型 Key 均已落盘，关闭浏览器/电脑不会丢失。

## 项目位置
`C:\Users\DELL\Desktop\专业综合实践\3\medical_kg_qa\`

## 当前进度（已完成并实测通过）
- TuGraph 容器 `tugraph_demo`；Web `http://127.0.0.1:7070`（admin / `73@TuGraph`）；教学图 `medical_course_2026`。
- 全量清洗 751915 条；词典 252 条目；规则抽取 242 实体 / 9111 关系；**库内验收 251 节点、9117 关系，证据与 qa_id 零缺失**。
- 大模型链路已通：OpenAI 兼容协议，DeepSeek 网关（`config/.env` 内已填 `LLM_API_KEY`，下次直接用；可在 DeepSeek / 通义千问间切换）。
- 实验结果（`evaluation/experiment_results.csv`，逐条 `detail_*.csv`）：baseline 与 text2cypher 合法率 1.0、命中率 1.0、拒答 1.0；`no_schema` 命中率 0.5；`no_evidence`、`no_guard` 持平。
- 大模型抽取小样：`evaluation/llm_extract_sample.json`；六维质量评分 Q=0.917（`evaluation/quality_score.csv`）。
- 报告：`reports/实验报告.md`、`reports/实验报告.docx`、`reports/截图清单.md`；截图在 `reports/screenshots/`。

## 下次启动命令（PowerShell 7，项目根目录下）
1. 启动图数据库：
   ```powershell
   docker start tugraph_demo
   ```
2. 启动后端平台：
   ```powershell
   cd backend
   python -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
   访问 `http://127.0.0.1:8000/`（图谱 / 问答 / Schema / 评测）。
3. 大模型连通性自检（可选）：
   ```powershell
   cd scripts
   python llm_client.py
   ```
4. 重跑基线与消融实验（可选）：
   ```powershell
   cd scripts
   python run_experiments.py
   ```

## 剩余待办
1. **人工金标准**：标注 `data/annotation/annotation_template.csv`（40 条，实体/关系），另存 `annotation_gold.csv`；再跑 `scripts/evaluate.py` 出规则法/大模型法 P/R/F1 与错误分析（对应截图 07、11、12）。
2. **降噪**：对规则法误挂的症状/药物/检查抽检清理；补 `HAS_COMPLICATION`、`SIMILAR_TO` 两类疾病间关系实例。
3. **GitHub 提交**：本机未装 Git CLI；报告定稿后建仓推送，链接交学习通。`.gitignore` 已排除 `config/.env`、原始数据与可再生大文件。

## 关键入口
- 报告主文档：`reports/实验报告.md`（导出 Word：`python reports/build_docx.py`）
- 实验结果：`evaluation/experiment_results.csv`、`evaluation/detail_*.csv`
- 配置：`config/.env`（密钥，不入库）、`config/.env.example`（模板）
- 后端：`backend/main.py`；前端：`backend/index.html`、`backend/static/app.js`
