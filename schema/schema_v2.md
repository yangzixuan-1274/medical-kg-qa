# Schema v2（在 v1 基础上迭代）

> 迭代依据：v1 跑通演示后，人工标注与错误分析中发现「疾病之间缺少关联」，
> 且溯源信息分散。本版补疾病间关系，并把证据/溯源属性固化到关系上。

## 相对 v1 的变更

### 1. 新增疾病—疾病关系

| 关系 | 方向 | 含义 | 成立条件 / 证据 |
|---|---|---|---|
| HAS_COMPLICATION | Disease → Disease | 前者可并发后者（并发症） | 原文或 answer 明确提及「并发/引起/导致」 |
| SIMILAR_TO | Disease → Disease | 症状或表现相似，需鉴别 | 原文有「鉴别/类似/需区分」表述；双向可重复标注 |

示例：
- 糖尿病 -[HAS_COMPLICATION]-> 糖尿病肾病
- 胃食管反流病 -[SIMILAR_TO]-> 慢性胃炎（症状均含反酸、上腹不适）

### 2. 关系属性统一补充溯源

每条关系三元组携带：

| 属性 | 含义 |
|---|---|
| qa_id | 来源问答编号，可回溯到 questions/answers 原始记录 |
| evidence | 支持该关系的原文片段（question 或 answer 中的句子） |
| source_field | 证据来自 `question` 还是 `answer`（优先 answer） |
| scope | `general`（普遍结论）/ `case_specific`（具体情境建议） |
| review_status | `课堂参考，未经医学核验` |

### 3. 实体归一约定（落地到导入环节）

- 同义词表维护在 `data/processed/synonym_map.csv`：原始表述 → 标准实体名。
- 节点 `name` 存标准名，别名写入 `aliases` 数组属性，避免重复节点。

## 取舍与风险

- 并发症关系必须有原文/answer 证据，**禁止仅凭医学常识或共现自动建立**，防止幻觉。
- `SIMILAR_TO` 仅用于鉴别提示，不等同于同一种疾病；问答展示时需说明。
- 若课堂子集样本不足，疾病间关系可以少量保留并在报告中说明覆盖局限。
