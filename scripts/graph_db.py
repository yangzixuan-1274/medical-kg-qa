# -*- coding: utf-8 -*-
"""
TuGraph 连接层，走 REST 接口
从 config/.env 读取主机、端口、账号、密码；登录 POST /login 取 jwt，后续请求带 Authorization: Bearer <jwt>；Cypher POST /cypher，请求体 {"graph": <图名>, "script": <cypher>}；返回结果 result 为二维数组，配合 header 列名转成字典列表，便于上层使用。
"""
import os
import json
import requests

BASE = os.path.join(os.path.dirname(__file__), "..")


def _env():
    env_path = os.path.join(BASE, "config", ".env")
    if os.path.exists(env_path):
        for line in open(env_path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


class TuGraphClient:
    def __init__(self, graph=None):
        _env()
        self.host = os.environ.get("TUGRAPH_HOST", "127.0.0.1")
        self.http_port = os.environ.get("TUGRAPH_HTTP_PORT", "7070")
        self.user = os.environ.get("TUGRAPH_USER", "")
        self.password = os.environ.get("TUGRAPH_PASSWORD", "")
        self.graph = graph or os.environ.get("TUGRAPH_GRAPH", "medical_course_2026")
        self.base = f"http://{self.host}:{self.http_port}"
        self._token = None

    def login(self):
        if not self.user or not self.password:
            raise RuntimeError("未配置 TuGraph 账号密码：请在 config/.env 填写 TUGRAPH_USER 与 TUGRAPH_PASSWORD")
        resp = requests.post(
            f"{self.base}/login",
            json={"user": self.user, "password": self.password},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data.get("jwt") or data.get("data", {}).get("authorization")
        if not self._token:
            raise RuntimeError("登录失败：未获取到 jwt")
        return True

    def _headers(self):
        h = {"Content-Type": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    @staticmethod
    def _rows_to_dicts(payload: dict):
        """result 二维数组 + header 列名 → 字典列表。"""
        header = [h["name"] for h in payload.get("header", [])]
        rows = payload.get("result", []) or []
        return [dict(zip(header, row)) for row in rows]

    def run_cypher(self, cypher: str, graph=None, ignore_error: bool = False):
        graph = graph or self.graph
        resp = requests.post(
            f"{self.base}/cypher",
            headers=self._headers(),
            json={"graph": graph, "script": cypher},
            timeout=10,
        )
        if ignore_error and resp.status_code >= 400:
            return []
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("success") not in (None, 0, "0", True):
            raise RuntimeError(payload.get("errorMessage", "Cypher 执行失败"))
        return self._rows_to_dicts(payload)

    def get_schema(self):
        """返回当前图 Schema 字典；失败返回空列表。"""
        try:
            return self.run_cypher("CALL dbms.graph.getGraphSchema()")
        except Exception:
            return []

    def list_labels(self, label_type="vertex"):
        """解析 Schema，返回已有标签名集合。"""
        labels = set()
        for row in self.get_schema():
            raw = row.get("schema") if isinstance(row, dict) else None
            if not raw:
                continue
            try:
                schema = json.loads(raw) if isinstance(raw, str) else raw
                # 双层嵌套：{"schema": [...]} → 取内层数组
                if isinstance(schema, dict) and "schema" in schema:
                    schema = schema["schema"]
            except json.JSONDecodeError:
                continue
            for item in schema:
                if isinstance(item, dict) and item.get("type", "").lower() == label_type:
                    labels.add(item.get("label"))
        return labels

    def list_graphs(self):
        """返回当前可见图项目（通过各图计数探测；列表接口版本相关，失败返回空）。"""
        try:
            resp = requests.get(f"{self.base}/db/graphs", headers=self._headers(), timeout=5)
            if resp.ok:
                return resp.json()
        except requests.RequestException:
            pass
        return []

    def export_graph(self, limit=500):
        """导出节点与边，供前端力导向图渲染。
        兼容说明：本版本对节点空 description 属性取值会 500，故节点只查 name，描述在侧补空。"""
        node_q = (f"MATCH (n) RETURN labels(n) AS label, id(n) AS vid, "
                  f"n.name AS name LIMIT {limit}")
        edge_q = (f"MATCH (a)-[r]->(b) RETURN id(a) AS src, id(b) AS dst, "
                  f"type(r) AS rel, COALESCE(r.qa_id, '') AS qa_id, "
                  f"COALESCE(r.evidence, '') AS evidence LIMIT {limit}")
        nodes = self.run_cypher(node_q)
        for n in nodes:
            n.setdefault("desc", "")
            raw_label = n.get("label", "")
            n["label"] = raw_label.strip("[]") or "Unknown"
        edges = self.run_cypher(edge_q)
        return {"nodes": nodes, "edges": edges}


if __name__ == "__main__":
    try:
        c = TuGraphClient(graph="epinions_trust")
        c.login()
        print("连接成功:", c.base, "图谱:", c.graph)
        print(c.run_cypher("MATCH (n) RETURN labels(n) AS label, count(n) AS cnt"))
    except Exception as e:
        print("连接失败:", e)
