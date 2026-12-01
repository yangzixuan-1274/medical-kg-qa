# 人工标注规范（课堂子集 40 条 · 金标准）

> 目的：为规则法 / 大模型法抽取提供对照基准，计算 P / R / F1。
> 标注对象：`annotation_template.csv` 中每条 QA 的 `question` 与 `answer`。
> 原则：**只标注原文明确提及的内容，不凭医学常识补充**；每条关系必须有原文证据。

## 一、实体标注（名词 → 节点类型）

在 `entities` 列填 JSON 数组，每个实体含 `text`（原文原词）与 `type`：

| type | 含义 | 示例 |
|---|---|---|
| Disease | 疾病 | 高血压、糖尿病、偏头痛、胃食管反流病 |
| Symptom | 症状 | 头晕、腹胀、反酸、多饮 |
| Drug | 药品 | 阿司匹林、党参 |
| Examination | 检查 | 血压测定、脑电图、头颅MR |
| Department | 科室 | 心内科、消化内科 |

要求：
- 实体边界要准确：不要把「血压」从「高血压」里错切成检查；
- 同义词先记原词，归一在融合阶段处理（如「测量血压」→「血压测定」）；
- 原文没出现的实体不要补。

示例：
```json
[{"text":"高血压","type":"Disease"},{"text":"头晕","type":"Symptom"},{"text":"血压测定","type":"Examination"}]
```

## 二、关系标注（动词/联系 → 关系类型）

在 `relations` 列填 JSON 数组，含 `head`、`rel`、`tail`、`evidence`、`scope`：

| rel | 方向 | 含义 |
|---|---|---|
| HAS_SYMPTOM | Disease → Symptom | 疾病有该症状 |
| USES_DRUG | Disease → Drug | 疾病使用该药物 |
| BELONGS_TO | Disease → Department | 疾病所属科室 |
| REQUIRES_EXAM | Disease → Examination | 疾病需要/建议的检查 |
| HAS_COMPLICATION | Disease → Disease | 并发症（v2） |
| SIMILAR_TO | Disease → Disease | 需鉴别的相似疾病（v2） |

字段说明：
- `evidence`：支持该关系的原文片段（question 或 answer 中的原句）；
- `scope`：`general`（普遍结论）/ `case_specific`（具体情境下的建议，如「医生建议先检查」）；
- 仅凭两词共现、或凭常识推断的关系，**不标注**。

示例：
```json
[
  {"head":"高血压","rel":"HAS_SYMPTOM","tail":"头晕","evidence":"高血压患者出现头晕","scope":"general"},
  {"head":"高血压","rel":"RECOMMENDS_EXAM","tail":"血压测定","evidence":"医生建议测量血压","scope":"case_specific"}
]
```

## 三、标注流程

1. 先读 question，再读 answer；实体优先从 answer 中确认（answer 为医生结论，优先级更高）；
2. 先圈名词实体，再判断实体间动词关系；
3. 每条关系回填证据片段与适用范围；
4. 拿不准的记入 `note` 列，留待讨论，不要硬标；
5. 完成后另存为 `annotation_gold.csv`（模板另存，不要覆盖）。

## 四、常见易错点（对应课件 P17）

- 词典误匹配：「高血压」里的「血压」不是检查实体；
- 情境建议 ≠ 普遍事实：「建议做脑电图」标 `case_specific`；
- 漏抽：词典未收录的疾病（如「胃食管反流病」）仍要人工标出；
- 关系方向：head 是疾病，tail 是症状/药物/检查/科室，不要反接。
