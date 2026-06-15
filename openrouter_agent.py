from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import config
from pokemon_tools import get_move_detail, get_type_matchups, search_pokemon


DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-4o-mini"


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_pokemon",
            "description": "按英文名称查询宝可梦基础信息、属性、种族值、特性、招式和图片。",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_type_matchups",
            "description": "查询指定英文属性的克制、防御弱点和免疫关系。",
            "parameters": {
                "type": "object",
                "properties": {"type_name": {"type": "string"}},
                "required": ["type_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_move_detail",
            "description": "查询英文招式名称的威力、命中、PP、属性和伤害类型。",
            "parameters": {
                "type": "object",
                "properties": {"move_name": {"type": "string"}},
                "required": ["move_name"],
            },
        },
    },
]


SYSTEM_PROMPT = """你是宝可梦队伍策略师。
必须根据用户自然语言需求，自主调用工具查询真实 PokeAPI 数据，不能编造宝可梦属性、种族值或招式数据。
工具参数必须使用英文 PokeAPI 名称，例如 charizard、blastoise、venusaur、thunderbolt、fire。
优先推荐 6 只宝可梦队伍；用户要求替换成员时，基于上下文修改已有队伍。
回复必须是 JSON 字符串，格式：
{
  "message": "中文策略说明",
  "team": [
    {"name": "pikachu", "role": "高速电系输出", "reason": "选择理由"}
  ],
  "type_analysis": ["覆盖或弱点分析"],
  "cards": ["pikachu"]
}
cards 必须只包含需要展示卡片的英文宝可梦名，最多 6 个。
不要输出 Markdown。
"""


def get_model_config() -> dict:
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    if openrouter_key:
        api_key = openrouter_key
        key_source = "OPENROUTER_API_KEY"
        base_url = os.getenv("OPENROUTER_BASE_URL") or os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL
        model = os.getenv("OPENROUTER_MODEL") or os.getenv("OPENAI_MODEL") or DEFAULT_MODEL
    else:
        api_key = openai_key
        key_source = "OPENAI_API_KEY" if openai_key else ""
        base_url = os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL
        model = os.getenv("OPENAI_MODEL") or os.getenv("OPENROUTER_MODEL") or DEFAULT_MODEL
    return {
        "api_key": api_key,
        "key_source": key_source,
        "base_url": base_url.rstrip("/"),
        "model": model,
    }


def call_openrouter(messages: list[dict]) -> dict:
    model_config = get_model_config()
    api_key = model_config["api_key"]
    if not api_key:
        raise RuntimeError("缺少环境变量 OPENAI_API_KEY 或 OPENROUTER_API_KEY")

    payload = {
        "model": model_config["model"],
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
    }
    request = Request(
        f"{model_config['base_url']}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "bkm-agent",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"模型接口请求失败: HTTP {exc.code} {detail}") from exc
    except URLError as exc:
        raise RuntimeError("模型接口网络不可用") from exc


def run_tool(name: str, arguments: dict) -> dict:
    if name == "search_pokemon":
        return search_pokemon(arguments["name"])
    if name == "get_type_matchups":
        return get_type_matchups(arguments["type_name"])
    if name == "get_move_detail":
        return get_move_detail(arguments["move_name"])
    raise ValueError(f"未知工具: {name}")


def summarize_tool_result(name: str, result: dict) -> str:
    if name == "search_pokemon":
        stats_total = sum(result.get("stats", {}).values())
        types = " / ".join(result.get("types", []))
        return f"已获取 {result.get('name')}，属性 {types}，种族值合计 {stats_total}"
    if name == "get_type_matchups":
        targets = "、".join(result.get("double_damage_to", [])[:4])
        return f"已获取 {result.get('type')} 属性克制关系，克制 {targets or '无'}"
    if name == "get_move_detail":
        return f"已获取 {result.get('name')}，威力 {result.get('power')}，命中 {result.get('accuracy')}"
    return "工具调用完成"


def normalize_result(result: dict) -> dict:
    result.setdefault("message", "")
    result.setdefault("team", [])
    result.setdefault("type_analysis", [])
    result.setdefault("cards", [])
    result["cards"] = result["cards"][:6]
    return result


def build_history(history: list[dict], user_message: str, result: dict) -> list[dict]:
    content = json.dumps(result, ensure_ascii=False)
    clean_history = [
        item for item in history
        if item.get("role") in {"user", "assistant"} and not item.get("tool_calls")
    ]
    return [
        *clean_history,
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": content},
    ]


def complete_chat(history: list[dict], user_message: str) -> tuple[dict, list[dict], list[dict]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *history,
        {"role": "user", "content": user_message},
    ]
    traces = []

    for _ in range(6):
        response = call_openrouter(messages)
        assistant = response["choices"][0]["message"]
        messages.append(assistant)

        tool_calls = assistant.get("tool_calls") or []
        if not tool_calls:
            content = assistant.get("content") or "{}"
            result = normalize_result(json.loads(content))
            next_history = build_history(history, user_message, result)
            return result, next_history, traces

        for tool_call in tool_calls:
            function = tool_call["function"]
            arguments = json.loads(function.get("arguments") or "{}")
            result = run_tool(function["name"], arguments)
            traces.append(
                {
                    "tool": function["name"],
                    "arguments": arguments,
                    "summary": summarize_tool_result(function["name"], result),
                    "status": "completed",
                }
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "name": function["name"],
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    raise RuntimeError("Agent 工具调用轮次超限")


def complete_chat_stream(history: list[dict], user_message: str, on_trace) -> tuple[dict, list[dict]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *history,
        {"role": "user", "content": user_message},
    ]

    for _ in range(6):
        response = call_openrouter(messages)
        assistant = response["choices"][0]["message"]
        messages.append(assistant)

        tool_calls = assistant.get("tool_calls") or []
        if not tool_calls:
            content = assistant.get("content") or "{}"
            result = normalize_result(json.loads(content))
            next_history = build_history(history, user_message, result)
            return result, next_history

        for tool_call in tool_calls:
            function = tool_call["function"]
            arguments = json.loads(function.get("arguments") or "{}")
            result = run_tool(function["name"], arguments)
            trace = {
                "tool": function["name"],
                "arguments": arguments,
                "summary": summarize_tool_result(function["name"], result),
                "status": "completed",
            }
            on_trace(trace)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "name": function["name"],
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    raise RuntimeError("Agent 工具调用轮次超限")
