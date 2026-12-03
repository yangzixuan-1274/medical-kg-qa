# 医疗知识图谱构建与 Text2Cypher 问答系统

把中文医患对话转成结构化知识图谱，并在图谱之上提供自然语言问答与可视化核查平台。

数据源：[Chinese Medical Dialogue Data](https://github.com/Toyhom/Chinese-medical-dialogue-data) 中文医疗对话数据集（799743 条问答，清洗后 751915 条全量参与抽取）
图数据库：TuGraph　问答模型：DeepSeek（OpenAI 兼容协议，可切换通义千问）

![从原始语料到问答平台的处理链路](reports/screenshots/24-pipeline.png)

## 系统构成

系统分四层。数据层完成语料清洗与字段规范化；知识层负责 Schema 设计、实体关系抽取、融合与入库；服务层承担 Text2Cypher 的生成、只读校验与查询执行；交互层以单页应用呈现图谱、问答、Schema 与评测四个面板。

设计上以证据驱动为硬约束：每条关系都携带来源 `qa_id` 与原文片段，不接受只有词共现而无语义支持的三元组。规则法承担全量覆盖，大模型承担精度补充与对照验证，二者适用边界由量化指标界定。凭据与配置经环境变量注入，不进入版本库。

## 结果

| 项目 | 结果 |
|---|---|
| 图谱规模 | 251 个节点、9232 条关系，溯源属性零缺失 |
| 结构 | 5 类节点（Disease / Symptom / Drug / Department / Examination）、6 类关系 |
| 实体抽取 | 规则法 P 0.835 / R 0.288 / F1 0.428；大模型法 P 0.937 / R 0.940 / F1 0.938 |
| 关系抽取 | 规则法 P 0.227 / R 0.172 / F1 0.195；大模型法 P 0.474 / R 0.818 / F1 0.600 |
| 图谱质量 | 六维评分综合 1.000（补全疾病间关系前 R 维为 0.667） |
| 问答链路 | 测试集 6 条样本 Cypher 合法率 1.000、答案命中率 1.000，可正确拒答超范围问题 |
| 消融 | 5 个变体；去掉 Schema 注入后答案命中率降至 0.500 |

评测口径与边界写在报告里：6 条样本只用于验证链路可用性，不构成统计意义上的效果结论；`no_evidence` 与 `no_guard` 在本测试集上未体现差异，属"未测出差异"而非"无作用"。

## 快速开始

前置条件：Docker、Python 3.10+、可访问的 TuGraph 实例。

```powershell
# 1 启动图数据库（镜像内已固化版本，端口映射固定）
docker start tugraph_demo

# 2 填写连接配置：图名、地址、账号、密码
copy config\.env.example config\.env

# 3 建图与点边标签
python scripts\init_schema.py

# 4 批量入库（实体归一、关系去重、客户端幂等写入）
python scripts\import_batch.py

# 5 启后端与页面
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000/`。TuGraph 容器未启动时接口会失败，前端自动回落为 HTML 关系卡片，页面仍可说明数据形态。

数据准备阶段按 `clean_dialogue.py`（清洗）→ `expand_dict.py`（词典扩充）→ `batch_extract.py`（全量抽取）→ `disease_relations.py`（疾病间关系补全）的顺序执行；评测阶段用 `run_full_eval.py` 与 `run_experiments.py` 产出 `evaluation/` 下的指标与明细表。

## 目录

```
backend/          FastAPI 服务与单页前端（图谱 / 问答 / Schema / 评测四面板）
config/           配置模板 .env.example
data/             标注规范与金标准、字段映射表、医学词典、疾病关系候选
evaluation/       指标表、消融明细、测试集、质量评分与错误清单
prompts/          NER、RE、Text2Cypher 三组提示词
reports/          技术报告与时序截图证据（27 项）
schema/           Schema v1 与 v2 定义
scripts/          清洗、抽取、入库、问答、评测、绘图六组脚本
```

## 数据说明

原始语料为 [Chinese Medical Dialogue Data](https://github.com/Toyhom/Chinese-medical-dialogue-data) 的六个科室 CSV 加一份内科抽样文件（合计 358 MB）。仓库公开统计为 792099 条问答对，加上抽样文件后共 799743 条。该数据集体量超过版本库承载能力，未纳入仓库，可按 GitHub 仓库重新下载后置于 `data/raw/` 复现，脚本按子目录递归读取，科室层级可原样保留。清洗输出 `qa_clean.csv`、分层子集 `subset_sample.csv`、抽取结果 `extracted_nodes.csv` 与 `extracted_edges.csv` 同理保留在本地。

仓库保留的是可核对的小体量产物：字段映射表、医学词典、标注金标准、评测指标与全部处理脚本。按上述脚本顺序执行即可由原始语料重建图谱，`reports/screenshots/` 下每一步都有对应的命令输出或界面留存，可与报告正文逐条对照。

## 报告

完整技术报告见 [reports/医疗知识图谱问答系统.md](reports/医疗知识图谱问答系统.md)，覆盖环境部署、图谱构建（数据清洗 · 建模 · 抽取 · 融合 · 质量评估）、Text2Cypher 问答、功能测试与消融对比、可视化平台与后续工作，并记录了流程中两次按评测结论回退的判定依据。

![问答面板：生成 Cypher 与答案列表](reports/screenshots/15-text2cypher-flow.png)

系统输出仅为语料检索结果的呈现，所有结论标注「未经医学核验」，情境性建议标记 `case_specific`，不构成诊疗建议。
