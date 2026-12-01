# -*- coding: utf-8 -*-
"""打印图谱规模与类型分布，用于入库后快速核对与演示。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_db import TuGraphClient

c = TuGraphClient()
c.login()

nodes = c.run_cypher("MATCH (n) RETURN labels(n) AS label, count(n) AS cnt")
edges = c.run_cypher("MATCH ()-[r]->() RETURN type(r) AS rel, count(r) AS cnt")

total_n = sum(int(r["cnt"]) for r in nodes)
total_e = sum(int(r["cnt"]) for r in edges)
print("图: %s   节点 %d   关系 %d" % (c.graph, total_n, total_e))
print("节点分布: " + ", ".join("%s %s" % (r["label"].strip("[]"), r["cnt"]) for r in nodes))
print("关系分布: " + ", ".join("%s %s" % (r["rel"], r["cnt"]) for r in edges))
