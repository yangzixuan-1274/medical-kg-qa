# -*- coding: utf-8 -*-
"""
大模型客户端（OpenAI 兼容协议，可切换 DeepSeek / 通义千问 DashScope）

提供商与端点（OpenAI 兼容 /chat/completions）：
  - deepseek：base_url https://api.deepseek.com/v1 ，模型 deepseek-chat
  - dashscope：base_url https://dashscope.aliyuncs.com/compatible-mode/v1 ，模型 qwen-plus
配置项见 config/.env.example。
Key 从 config/.env 读取；未配置时给出明确提示，不影响规则法流程；统一封装：读 Prompt 模板 → 填变量 → 调模型 → 解析 JSON；抽取结果仍由 Python 做类型/字段校验，模型只负责理解文本。
"""
import os
import json
import re
import requests

BASE = os.path.join(os.path.dirname(__file__), "..")
PROMPT_DIR = os.path.join(BASE, "prompts")

_PROVIDER_BASE = {
    "deepseek": "https://api.deepseek.com/v1",
    "dashscope": "https://dashscope.aliyuncs.com/compatible-mode/v1",
}
_PROVIDER_MODEL = {
    "deepseek": "deepseek-chat",
    "dashscope": "qwen-plus",
}


def _load_env():
    env_path = os.path.join(BASE, "config", ".env")
    if os.path.exists(env_path):
        for line in open(env_path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def get_config():
    """返回当前大模型配置；未配置 Key 时 key 为空，由 chat() 抛出明确提示。"""
    _load_env()
    provider = (os.environ.get("LLM_PROVIDER", "deepseek") or "deepseek").lower()
    key = os.environ.get("LLM_API_KEY", "") or os.environ.get("DASHSCOPE_API_KEY", "")
    base_url = os.environ.get("LLM_BASE_URL", "") or _PROVIDER_BASE.get(provider, _PROVIDER_BASE["deepseek"])
    model = os.environ.get("LLM_MODEL", "") or _PROVIDER_MODEL.get(provider, _PROVIDER_MODEL["deepseek"])
    return {"provider": provider, "key": key, "base_url": base_url.rstrip("/"), "model": model}


def render(template_name, **kwargs):
    path = os.path.join(PROMPT_DIR, template_name)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for k, v in kwargs.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def chat(prompt, temperature=None):
    """调用大模型，返回文本；未配置 Key 或网络失败时抛出带提示的 RuntimeError。"""
    cfg = get_config()
    if not cfg["key"]:
        raise RuntimeError("未配置 LLM_API_KEY：请在 config/.env 填入 DeepSeek（或通义千问）Key 后再运行大模型抽取。")
    temperature = temperature if temperature is not None else float(os.environ.get("LLM_TEMPERATURE", "0.1"))
    timeout = float(os.environ.get("LLM_TIMEOUT", "120"))
    try:
        resp = requests.post(
            cfg["base_url"] + "/chat/completions",
            headers={"Authorization": f"Bearer {cfg['key']}", "Content-Type": "application/json"},
            json={
                "model": cfg["model"],
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "stream": False,
            },
            timeout=timeout,
        )
    except requests.RequestException as e:
        raise RuntimeError(f"模型调用网络异常: {e}")
    if resp.status_code != 200:
        raise RuntimeError(f"模型调用失败: HTTP {resp.status_code} {resp.text[:200]}")
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def extract_json(text):
    """从模型输出中抽取 JSON 数组/对象，容忍前后解释文字与代码块。"""
    text = re.sub(r"```json|```", "", text).strip()
    match = re.search(r"[\[\{].*[\]\}]", text, re.S)
    if not match:
        return []
    try:
        return json.loads(match.group())
    except json.JSONDecodeError:
        return []


if __name__ == "__main__":
    # 连通性自检：配置 Key 后运行
    cfg = get_config()
    print("provider:", cfg["provider"], "| model:", cfg["model"], "| base_url:", cfg["base_url"])
    try:
        out = chat(render("ner_prompt.txt", text="高血压患者出现头晕，医生建议测量血压。"))
        print("模型输出:", out)
        print("解析结果:", extract_json(out))
    except RuntimeError as e:
        print(e)
