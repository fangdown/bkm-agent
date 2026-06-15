# bkm-agent 项目 Agent 说明

## 项目目标

构建宝可梦队伍策略师。用户输入自然语言对战需求后，后端 Agent 调用 OpenAI 兼容接口或 OpenRouter，并自主使用 PokeAPI Tool 查询真实数据，返回队伍推荐、属性分析和宝可梦卡片。

## 运行方式

```bash
cp .env.example .env
python3 agent_server.py
```

访问：

```text
http://127.0.0.1:8000
```

必须配置 `OPENAI_API_KEY` 或 `OPENROUTER_API_KEY` 其中之一。

## 配置优先级

- 存在 `OPENROUTER_API_KEY` 时优先使用 OpenRouter 配置
- 否则使用 `OPENAI_API_KEY`
- OpenRouter 模式优先读取 `OPENROUTER_BASE_URL` 和 `OPENROUTER_MODEL`
- OpenAI 兼容模式读取 `OPENAI_BASE_URL` 和 `OPENAI_MODEL`
- `OPENAI_BASE_URL` 默认 `https://openrouter.ai/api/v1`
- 默认模型为 `openai/gpt-4o-mini`

## 关键文件

- `agent_server.py`：HTTP 服务、静态资源、`/api/chat`、SSE 输出、多轮会话。
- `openrouter_agent.py`：模型调用、Tool 定义、Tool Calling 循环、结果 JSON 规范。
- `pokemon_tools.py`：PokeAPI 封装，包含 `search_pokemon`、`get_type_matchups`、`get_move_detail`。
- `app.js`：Chat 交互、SSE 读取、工具调用链路、队伍卡片、属性分析渲染。
- `index.html`：页面结构。
- `styles.css`：页面样式。
- `README.md`：启动、配置、测试说明。
- `架构设计文档.md`：架构、数据流、调用链路。
- `.env.example`：OpenAI 兼容接口和 OpenRouter 配置示例。

## 调用链路

```text
用户输入
  -> POST /api/chat
  -> complete_chat_stream
  -> 模型自主选择 Tool
  -> PokeAPI Tool 查询真实数据
  -> 模型输出 JSON
  -> 服务端补齐 cards 数据
  -> SSE 返回 trace / result / delta / done
  -> 前端展示回复、卡片、属性分析、工具调用详情
```

前端仅在收到 `trace` 事件后显示工具调用详情；没有 Tool 调用时不显示工具调用区域。

## Agent 输出约束

模型最终回复必须是 JSON 字符串：

```json
{
  "message": "中文策略说明",
  "team": [
    {"name": "pikachu", "role": "高速电系输出", "reason": "选择理由"}
  ],
  "type_analysis": ["覆盖或弱点分析"],
  "cards": ["pikachu"]
}
```

`cards` 只放英文 PokeAPI 名称，最多 6 个。

## Tool 约束

- `search_pokemon(name)`：查询宝可梦基础信息、属性、种族值、图片。
- `get_type_matchups(type_name)`：查询属性克制关系。
- `get_move_detail(move_name)`：查询招式威力、命中、PP、属性、伤害类型。

Tool 参数必须使用英文 PokeAPI 名称。

## 开发约束

- 不引入第三方依赖，当前项目仅使用 Python 标准库和原生 HTML/CSS/JS。
- 后端不要返回原始 JSON 给用户界面，前端应结构化展示卡片和分析。
- 修改接口或 SSE 事件时，同步更新 `app.js`、`README.md`、`架构设计文档.md`。

## 验证命令

```bash
python3 -m py_compile agent_server.py openrouter_agent.py pokemon_tools.py
node --check app.js
```

PokeAPI 连通性：

```bash
python3 - <<'PY'
from pokemon_tools import search_pokemon, get_type_matchups, get_move_detail
print(search_pokemon("pikachu")["stats"]["speed"])
print(get_type_matchups("fire")["double_damage_to"])
print(get_move_detail("thunderbolt")["power"])
PY
```
