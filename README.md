<h1 align="center">AgentForge</h1>
<p align="center">一个用于学习与实战的 <b>ReAct 架构 AI Agent</b> 框架</p>
<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?logo=python">
  <img src="https://img.shields.io/badge/Architecture-ReAct-orange">
  <img src="https://img.shields.io/badge/CLI-Interactive-green">
  <img src="https://img.shields.io/badge/Status-Phase_6_Core_Done,_Phase_7_In_Progress-brightgreen">
</p>

---

## 项目简介

**AgentForge** 是一个从零开始搭建的 AI Agent 框架，目标是复现类似 **Codex / Claude Code** 的命令行智能助手体验。它采用经典的 **ReAct（思考-行动-观察）** 循环作为核心引擎，让大模型不仅能"思考"，还能通过工具与真实世界交互。

> 本项目不仅是可用的工具，更是一套渐进式学习路线。每个模块都有清晰的设计文档和实现阶段，让你理解"为什么这样设计"，而不只是"怎么跑起来"。

---

## 核心能力

| 能力 | 说明 | 状态                   |
|------|------|----------------------|
| CLI 对话 | 命令行交互式聊天，支持上下文记忆 | 已完成                  |
| 文件读取 | 读取本地文件内容、列出目录 | 已完成                  |
| 文件写入 | 创建/修改文件（高危操作需确认） | ✅ 已完成                |
| 命令执行 | 执行 PowerShell 命令（高危操作需确认） | ✅ 已完成                |
| HTTP 请求 | 访问网页 API、抓取网络数据 | ✅ 已完成                |
| 网页搜索 | 集成 DuckDuckGo 搜索引擎查询信息 | ✅ 已完成 |
| 摘要记忆 | 对话过长时自动摘要，防止上下文溢出 | ✅ 已完成                |
| 技能系统 | 插件化扩展能力，支持 MCP 协议 | ✅ 已完成                |
| 规划器 | 复杂任务拆解为步骤清单 | 🔵大半完成               |
| 反思机制 | 生成回复后自我检查纠错 | 未实现                  |
| 安全护栏 | 高危操作拦截与用户确认 | ✅ 已完成                |
| 长期记忆 | 向量数据库存储用户偏好与项目背景 | Phase 7 实现           |

---

## 快速开始

### 1. 克隆仓库

```bash
git clone https://github.com/yourname/AgentForge.git
cd AgentForge
```

### 2. 创建虚拟环境并安装依赖

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux

pip install -r requirements.txt
```

### 3. 配置 API 密钥

复制配置文件模板，填入你的大模型 API 信息：

```bash
cp config.yaml.example config.yaml
```

编辑 `config.yaml`：

```yaml
llm:
  provider: "openai_compatible"
  api_key: "your-api-key-here"
  base_url: "https://api.example.com/v1"
  model: "your-model-id"
  max_tokens: 2048

memory:
  max_turns: 10
```

> **提示**：默认配置使用 [火山引擎（豆包）](https://www.volcengine.com/) 的 OpenAI 兼容接口，可无缝切换至 OpenAI、Azure、DeepSeek、Kimi 等任何兼容服务。

### 4. 启动 Agent

```bash
python main.py
```

启动后将看到欢迎界面，输入 `/exit` 退出对话，输入 `/reset` 清空当前会话记忆。

---

## 项目架构

AgentForge 采用模块化设计，将 Agent 拆分为 6 个核心代码模块和 3 个内嵌逻辑行为：

```
AgentForge/
├── main.py                    # 程序入口：初始化所有模块并启动 CLI
├── config.yaml                # 配置文件（含 API Key，已加入 .gitignore）
├── requirements.txt           # Python 依赖
├── design.md                  # 完整架构设计文档
│
├── agent/                     # 核心逻辑层
│   ├── cli.py                 # CLI 交互界面（输入、输出、确认提示）
│   ├── core.py                # Agent Core：ReAct 主控循环（Planner + Reflection）
│   ├── memory.py              # 记忆系统：上下文记忆 / 摘要记忆 / 长期记忆
│   ├── safety.py              # 安全护栏：危险操作拦截与确认
│   └── llm/                   # 大模型接口层
│       ├── base.py            # LLMInterface 抽象基类 + LLMResponse 数据结构
│       ├── openai_provider.py # OpenAI 兼容接口实现（含超时与错误处理）
│       └── prompt_based.py    # 基于 Prompt 解析的兜底实现（可选）
│
├── tools/                     # 工具系统
│   ├── base.py                # 工具定义的数据结构
│   ├── registry.py            # ToolRegistry：工具注册、获取、执行
│   └── built_in/              # 内置工具
│       ├── file_tools.py      # read_file, list_files, write_file
│       ├── shell_tools.py     # execute_command
│       └── web_tools.py       # http_request
│
├── skills/                    # 技能/插件系统
│   ├── base.py                # Skill 数据结构定义
│   ├── loader.py              # SkillLoader：扫描、加载、管理技能（含 MCP 兼容）
│   └── web_search/            # 示例技能：网页搜索
│       ├── skill.json         # 技能元信息
│       └── tools.py           # 技能提供的工具函数
│
└── tests/                     # 单元测试
    ├── test_cli.py
    ├── test_llm.py
    ├── test_memory.py
    ├── test_safety.py
    └── test_tools.py
```

### ReAct 核心循环

```
用户输入目标
    |
    v
[1] Reasoning（思考）  <- Agent 思考"我要做什么？"
    |
    v
[2] Action（行动）     <- Agent 调用一个工具
    |
    v
[3] Observation（观察）<- 工具返回结果
    |
    v
[回到第 1 步，直到 Agent 认为任务完成]
```

---

## 技术栈

| 依赖 | 用途 |
|------|------|
| `openai>=1.0.0` | 调用大模型 API（OpenAI 兼容格式） |
| `pyyaml` | 读取 `config.yaml` 配置 |
| `colorama` | 终端彩色输出 |
| `pytest` | 单元测试框架 |
| `requests` | HTTP 请求库 |
| `beautifulsoup4` | HTML 解析与清理 |
| `ddgs` | DuckDuckGo 搜索（技能系统依赖） |

---

## 实现路线图

项目按 7 个阶段渐进实现，当前已完成 **Phase 1~5**，Phase 6 进行中：

| 阶段 | 目标 | 里程碑                                                |
|------|------|----------------------------------------------------|
| Phase 1 | 让 Agent 能说话 | 基础 CLI 对话、上下文记忆、LLM 对接 ✅                           |
| Phase 2 | 让 Agent 有手 | 工具系统、ReAct 循环、文件读取 ✅                               |
| Phase 3 | 安全与命令执行 | 安全护栏、PowerShell 命令执行确认 ✅                           |
| Phase 4 | 上网与摘要记忆 | HTTP 请求、网页搜索、Summary Memory ✅                      |
| Phase 5 | 技能系统与 MCP | 插件化扩展、MCP 协议兼容 ✅                                   |
| Phase 6 | Planner 与 Reflection | 任务规划器、CLI 分色、/tools 命令、Python 执行、全局错误处理、重试机制 ✅ |
| Phase 7 | 长期记忆（可选进阶） | 向量数据库、Embedding 检索、跨会话记忆 🔵进行中                     |

---

## 设计哲学

1. **渐进式学习**：不一次性写完所有代码，每个 Phase 都是一个可运行的版本，边学边做。
2. **模块化解耦**：CLI、LLM、工具、记忆、安全各自独立，换界面或换模型只需改一个模块。
3. **安全第一**：所有文件写入、命令执行等高危险操作必须经过用户确认，防止意外破坏。
4. **可扩展性**：Skill 系统让 Agent 的能力像安装插件一样简单扩展，支持 MCP 行业标准协议。
5. **拒绝过度设计**：够用就好，但预留扩展空间。先跑通核心循环，再逐步优化体验。

---

## 贡献与参考

- 架构设计参考了 **ReAct** 论文（Reasoning + Acting）
- MCP 协议参考 [Anthropic Model Context Protocol](https://modelcontextprotocol.io/)
- UI 交互模式致敬 [Codex CLI](https://github.com/openai/codex) 与 [Claude Code](https://docs.anthropic.com/en/docs/agents-and-tools/claude-code/overview)

---

<p align="center">Made with curiosity and patience.</p>
