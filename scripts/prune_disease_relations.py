# -*- coding: utf-8 -*-
"""
疾病间关系人工抽检后的降噪：

用法：
  python prune_disease_relations.py --dry-run
  python prune_disease_relations.py
逐条核对 174 条的 evidence，剔除证据不支持、方向反了、把上位概念/否定句当正例的边；保留清单外的边；同时回写 evaluation/disease_relations_review.csv 的 verdict 列，作为抽检留痕。
"""
import os
import sys
import csv
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_db import TuGraphClient

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REVIEW = os.path.join(BASE, "evaluation", "disease_relations_review.csv")

# 证据不支持 / 方向错误 / 上位概念 / 否定句 等，逐条核对后剔除
DROP = [
    ("HAS_COMPLICATION", "冠心病", "高血压"),
    ("HAS_COMPLICATION", "心肌梗死", "房颤"),
    ("HAS_COMPLICATION", "感冒", "咽炎"),
    ("HAS_COMPLICATION", "扁桃体炎", "肾炎"),
    ("HAS_COMPLICATION", "支气管炎", "鼻炎"),
    ("HAS_COMPLICATION", "月经不调", "卵巢囊肿"),
    ("HAS_COMPLICATION", "癫痫", "脑损伤"),
    ("HAS_COMPLICATION", "直肠癌", "肠癌"),
    ("HAS_COMPLICATION", "糖尿病", "肝硬化"),
    ("HAS_COMPLICATION", "糖尿病", "哮喘"),
    ("HAS_COMPLICATION", "糖尿病", "心肌梗死"),
    ("HAS_COMPLICATION", "糖尿病", "感冒"),
    ("HAS_COMPLICATION", "糖尿病", "脑梗"),
    ("HAS_COMPLICATION", "糖尿病", "贫血"),
    ("HAS_COMPLICATION", "糖尿病", "高血压"),
    ("HAS_COMPLICATION", "结肠癌", "肠癌"),
    ("HAS_COMPLICATION", "肌瘤", "肺炎"),
    ("HAS_COMPLICATION", "肝硬化", "脂肪肝"),
    ("HAS_COMPLICATION", "肝硬化", "肝损伤"),
    ("HAS_COMPLICATION", "肝硬化", "新生儿黄疸"),
    ("HAS_COMPLICATION", "肠息肉", "直肠癌"),
    ("HAS_COMPLICATION", "肠息肉", "结肠癌"),
    ("HAS_COMPLICATION", "肠息肉", "肠炎"),
    ("HAS_COMPLICATION", "肾炎", "高血压"),
    ("HAS_COMPLICATION", "肾炎", "膀胱癌"),
    ("HAS_COMPLICATION", "胆结石", "新生儿黄疸"),
    ("HAS_COMPLICATION", "脑动脉硬化", "颈椎病"),
    ("HAS_COMPLICATION", "脑梗", "冠心病"),
    ("HAS_COMPLICATION", "脑炎", "癫痫"),
    ("HAS_COMPLICATION", "腺瘤", "肾炎"),
    ("HAS_COMPLICATION", "高血压", "糖尿病"),
    ("SIMILAR_TO", "乳腺癌", "腺瘤"),
    ("SIMILAR_TO", "偏头痛", "脑瘤"),
    ("SIMILAR_TO", "冠心病", "心肌梗死"),
    ("SIMILAR_TO", "感冒", "颈椎病"),
    ("SIMILAR_TO", "感冒", "慢性胃炎"),
    ("SIMILAR_TO", "慢性胃炎", "肝炎"),
    ("SIMILAR_TO", "斜疝", "疝气"),
    ("SIMILAR_TO", "疝气", "斜疝"),
    ("SIMILAR_TO", "新生儿黄疸", "感冒"),
    ("SIMILAR_TO", "新生儿黄疸", "肝炎"),
    ("SIMILAR_TO", "新生儿黄疸", "脑炎"),
    ("SIMILAR_TO", "新生儿黄疸", "贫血"),
    ("SIMILAR_TO", "直肠癌", "肠癌"),
    ("SIMILAR_TO", "糖尿病", "高血压"),
    ("SIMILAR_TO", "肝炎", "脂肪肝"),
    ("SIMILAR_TO", "肝炎", "胃病"),
    ("SIMILAR_TO", "肝炎", "新生儿黄疸"),
    ("SIMILAR_TO", "肝肿大", "脾肿大"),
    ("SIMILAR_TO", "肠息肉", "肠炎"),
    ("SIMILAR_TO", "肠炎", "感冒"),
    ("SIMILAR_TO", "肺炎", "脾肿大"),
    ("SIMILAR_TO", "胃癌", "肺癌"),
    ("SIMILAR_TO", "胆结石", "胆囊炎"),
    ("SIMILAR_TO", "腺瘤", "肉瘤"),
    ("SIMILAR_TO", "阑尾炎", "肠梗阻"),
    ("SIMILAR_TO", "高血压", "冠心病"),
    ("SIMILAR_TO", "高血压", "糖尿病"),
    # 复查补删：证据是「需鉴别的疾病清单」里的并列枚举，不是两者相似
    ("SIMILAR_TO", "偏头痛", "胆囊炎"),
    ("SIMILAR_TO", "胆囊炎", "偏头痛"),
]

DROP_SET = set(DROP)


def cypher_str(s):
    return str(s).replace("\\", "\\\\").replace("'", "\\'")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    client = TuGraphClient()
    client.login()

    deleted = miss = fail = 0
    for rel, head, tail in DROP:
        q = (f"MATCH (a:Disease {{name:'{cypher_str(head)}'}})-[r:{rel}]->(b:Disease {{name:'{cypher_str(tail)}'}}) "
             f"RETURN count(r) AS c")
        try:
            c = client.run_cypher(q)[0]["c"]
        except Exception as e:
            print("  查询失败:", head, rel, tail, repr(e)[:60])
            fail += 1
            continue
        if not c:
            miss += 1
            print("  未找到:", rel, head, "->", tail)
            continue
        if args.dry_run:
            deleted += 1
            continue
        try:
            client.run_cypher(
                f"MATCH (a:Disease {{name:'{cypher_str(head)}'}})-[r:{rel}]->(b:Disease {{name:'{cypher_str(tail)}'}}) DELETE r")
            deleted += 1
        except Exception as e:
            fail += 1
            print("  删除失败:", rel, head, "->", tail, repr(e)[:60])

    print(f"待删 {len(DROP)} 条：成功 {deleted}，未找到 {miss}，失败 {fail}"
          f"{'（干跑，未写库）' if args.dry_run else ''}")

    # 回写抽检结论，留痕
    if os.path.exists(REVIEW):
        rows = list(csv.DictReader(open(REVIEW, encoding="utf-8-sig")))
        for r in rows:
            key = (r["rel"], r["head"], r["tail"])
            r["verdict"] = "drop" if key in DROP_SET else "keep"
        with open(REVIEW, "w", newline="", encoding="utf-8-sig") as f:
            fields = list(rows[0].keys()) if rows else ["rel", "head", "tail", "evidence", "verdict"]
            if "verdict" not in fields:
                fields.append("verdict")
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        keep = sum(1 for r in rows if r["verdict"] == "keep")
        print(f"抽检留痕已回写：keep {keep}，drop {len(rows) - keep}")

    if not args.dry_run:
        for rel in ("HAS_COMPLICATION", "SIMILAR_TO"):
            c = client.run_cypher(f"MATCH ()-[r:{rel}]->() RETURN count(r) AS c")[0]["c"]
            print(f"  库内 {rel}: {c}")
        ec = client.run_cypher("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"]
        print(f"图谱关系总数: {ec}")


if __name__ == "__main__":
    main()
