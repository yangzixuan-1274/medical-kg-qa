# Schema v1（基础教学图，对应课件 P7–P8）

## 节点类型（名词实体）

| 标签 | 含义 | 统一属性 | 示例 |
|---|---|---|---|
| Disease | 疾病 | id, name, description, department? | 糖尿病、高血压、癫痫 |
| Symptom | 症状 | id, name, description | 多饮、多尿、头晕 |
| Drug | 药品 | id, name, description | 阿司匹林、党参 |
| Department | 科室 | id, name, description | 心内科、消化内科 |
| Examination | 检查 | id, name, description | 血压测定、脑电图、头颅MR |

## 关系类型（动词/联系）

| 关系 | 方向 | 含义 | 证据要求 |
|---|---|---|---|
| HAS_SYMPTOM | Disease → Symptom | 疾病有该症状 | 原文明确陈述 |
| USES_DRUG | Disease → Drug | 疾病使用该药物 | 医嘱或治疗方案 |
| BELONGS_TO | Disease → Department | 疾病所属科室 | 科室归属 |
| REQUIRES_EXAM | Disease → Examination | 疾病需要/建议的检查 | 标注 `case_specific` 时为情境建议 |

## v1 的局限（留给 v2 改进，对应老师「建模要多试几次、疾病之间关联」）

1. 疾病与疾病之间没有直接关系：并发症、合并症、相似疾病无法表达。
2. 关系证据字段尚未统一：缺 qa_id、证据片段、适用范围标记。
3. 实体同义归一规则未纳入 Schema 层（如「测量血压」→「血压测定」）。

> v2 在此基础上补充疾病间关系与溯源属性，演进记录见 `schema_v2.md`。
