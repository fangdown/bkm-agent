# bkm-agent

宝可梦队伍策略师。用户用自然语言描述对战需求或偏好，后端 Agent 通过 OpenRouter 或 OpenAI 兼容接口调用大语言模型，并自主使用 PokeAPI 工具查询宝可梦、属性克制和招式数据，最终推荐队伍组合。

## 技术栈

- Python 3
- Python 标准库 HTTP Server
- OpenAI-compatible Chat Completions API
- PokeAPI
- HTML / CSS / JavaScript

## 目录结构

```text
bkm-agent/
  agent_server.py         # 本地 HTTP 服务与 Chat API
  openrouter_agent.py     # OpenRouter Agent 与 tool calling
  pokemon_tools.py        # PokeAPI 工具函数
  index.html              # Chat 页面
  app.js                  # 前端交互与卡片渲染
  styles.css              # 页面样式
  AGENT.md                # 项目 Agent 说明
  .env.example            # 环境变量示例
  README.md
  需求文档.md
  架构设计文档.md
```

## 安装依赖

无需安装第三方依赖。

## 本地启动

方式一：使用 `.env`：

```bash
cp .env.example .env
# 编辑 .env，填入 OpenRouter 或 OpenAI 兼容接口配置
python3 agent_server.py
```

方式二：使用系统环境变量：

```bash
export OPENAI_BASE_URL=https://你的中转站/v1
export OPENAI_API_KEY=你的_API_Key
export OPENAI_MODEL=gpt-4o-mini
python3 agent_server.py
```

OpenRouter 配置：

```bash
export OPENROUTER_API_KEY=你的_OpenRouter_Key
export OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
export OPENROUTER_MODEL=openai/gpt-4o-mini
python3 agent_server.py
```

浏览器打开：

```text
http://127.0.0.1:8000
```

## 构建命令

无需构建。

## 测试命令

```bash
python3 -m py_compile agent_server.py openrouter_agent.py pokemon_tools.py
```

PokeAPI 连通性验证：

```bash
python3 - <<'PY'
from pokemon_tools import search_pokemon, get_type_matchups, get_move_detail
print(search_pokemon("pikachu")["stats"]["speed"])
print(get_type_matchups("fire")["double_damage_to"])
print(get_move_detail("thunderbolt")["power"])
PY
```

## 环境变量配置

- `OPENAI_BASE_URL`：可选，OpenAI 兼容接口地址，默认 `https://openrouter.ai/api/v1`。
- `OPENAI_API_KEY`：可选，OpenAI 兼容接口 API Key。
- `OPENAI_MODEL`：可选，OpenAI 兼容接口模型名。
- `OPENROUTER_API_KEY`：可选，OpenRouter API Key。
- `OPENROUTER_BASE_URL`：可选，OpenRouter 接口地址，默认 `https://openrouter.ai/api/v1`。
- `OPENROUTER_MODEL`：可选，OpenRouter 模型名，默认 `openai/gpt-4o-mini`。

必须配置 `OPENAI_API_KEY` 或 `OPENROUTER_API_KEY` 其中之一。
同时存在时优先使用 `OPENROUTER_API_KEY`。

也可以写入项目根目录 `.env`，格式参考 `.env.example`。

## 调用链路

```text
用户输入
  -> POST /api/chat
  -> Agent 自主选择 Tool
  -> search_pokemon / get_type_matchups / get_move_detail
  -> PokeAPI 返回真实数据
  -> Agent 生成队伍策略 JSON
  -> 服务端补齐卡片数据
  -> 前端展示回复、队伍卡片、属性分析、工具调用详情
```

前端仅在本轮实际发生 Tool 调用时显示工具调用详情。

## 部署说明

待补充。

## 常用脚本说明

- `python3 agent_server.py`：启动 Web Chat 和后端 Agent。
- `python3 -m py_compile agent_server.py openrouter_agent.py pokemon_tools.py`：检查 Python 语法。

## 许可证

待补充。
