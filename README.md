# 🧠 MindParse (智析) — AI 多维分析系统

> 基于 **LangGraph + FastAPI + PGVector** 的智能学习助手，拥有现代化、有机柔和的沉浸式前端工作台。

**MindParse (智析)** 是一款能够自动整合多来源（文本、URL、PDF）学习文档，提取结构化摘要并形成个人化「向量知识库」的智能应用。系统能够根据意图识别，自动区分你的自然语言聊天指令，并在需要时通过精准的 RAG（检索增强生成）提供包含上下文的回答。

## ✨ 核心特性

- 📥 **智能内容收录**：支持拖拽上传 PDF 文件、粘贴 URL 或普通文本内容。
- 🧠 **双擎存储机制**：自动将内容进行段落化切分（Chunking），并同步存入 PGVector (向量库) 以及 PostgreSQL 关系型 `notes` 表，实现语义搜索与完整笔记留存的完美结合。
- 💬 **流式动态问答**：带有上下文感知的多轮智能对话界面。融合 Intent Classification (意图识别) 机制，系统自动判断是否需要检索本地向量库，支持 SSE 实时流式输出。
- 🔍 **语义检索 & 学科过滤**：摆脱传统关键词束缚，通过高维向量进行文本相似度语义搜索；支持结果数量动态调整与自动生成的学科标签过滤。
- 🎨 **现代化柔和 UI**：抛弃传统冰冷后台感，采用极简有机的「柔蓝渐变 + 毛玻璃质感 (Glassmorphism)」的设计系统，提供出色的着陆页与三栏式工作台体验。

## 📂 项目结构

```text
├── frontend/             # 前端 UI（原生 HTML/CSS/JS + 毛玻璃设计）
│   ├── index.html        # 产品着陆页 (Landing Page)
│   ├── app.html          # 沉浸式工作台 (Dashboard)
│   ├── style.css         # UI 设计系统
│   └── app.js            # 核心业务交互逻辑
├── api/                  # FastAPI 接口层
│   ├── routers/
│   │   ├── content.py    # 文档存储 & PDF 上传处理
│   │   ├── chat.py       # 对话推理 & SSE 查询
│   │   ├── search.py     # 向量语义检索
│   │   └── notes.py      # PostgreSQL 关系型笔记读取
├── core/
│   ├── vector_store.py   # PGVector 封装
│   └── note_store.py     # asyncpg 关系表同步封装
├── workflows/
│   ├── content_store.py  # LangGraph：内容处理、学科打标、拆分、入库
│   └── conversation.py   # LangGraph：意图判断、RAG 检索增强
├── main.py               # FastAPI 服务的主入口 (同时通过 /static 托管前端)
└── setup.sh              # 环境与 DB 一键初始化脚本
```

## 🛠️ 前置环境

- **Python** ≥ 3.13
- **uv** — 高性能 Python 包管理器 ([安装页面](https://docs.astral.sh/uv/getting-started/installation/))
- **PostgreSQL 系统**（需安装并启用 **pgvector** 插件）

## 🚀 快速开始

### 方式一：一键初始化 (推荐)

此脚本会自动检查环境依赖、安装 uv 库、引导配置 `.env` 密钥文件，并自动连接 PostgreSQL 验证和创建向量拓展。

```bash
chmod +x setup.sh
./setup.sh
```

### 方式二：手动配置

**1. 安装依赖**

```bash
uv sync
```

**2. 配置环境变量**

```bash
cp .env.example .env
```

随后编辑 `.env` 文件，填入你的 `API_KEY`、`SILICONFLOW_API_KEY` 以及数据库信息。

若你只配置了一个可用的 SiliconFlow 密钥，也可以只填 `SILICONFLOW_API_KEY`（推荐）。

**3. 安装数据库扩展**
需确保你的 postgres 数据库已建立并赋予 `vector` 权限：

```sql
CREATE DATABASE learning_sources;
\c learning_sources
CREATE EXTENSION IF NOT EXISTS vector;
```

**4. 启动后端及前端服务**

```bash
uv run uvicorn main:app --reload
```

服务启动后，打开浏览器访问：

- **产品主页**: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **进入工作台**: [http://127.0.0.1:8000/app](http://127.0.0.1:8000/app)
- **后端 API 文档**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

## 🧯 常见问题

### 1) PDF/内容入库失败：`Error code: 401 - Api key is invalid`

这通常发生在向量嵌入阶段（`langchain_siliconflow` 调用）。请按顺序排查：

1. 检查 `.env` 中的 `SILICONFLOW_API_KEY` 是否为有效密钥（避免多余空格或引号）。
2. 检查 `SILICONFLOW_BASE_URL` 是否与你的密钥对应，默认建议：`https://api.siliconflow.cn/v1/`。
3. 修改 `.env` 后重启服务，再重新上传 PDF。

项目已内置更清晰的鉴权错误提示：当密钥无效时，会在后端日志中直接给出 `SILICONFLOW_API_KEY` 排查建议。

也可以直接访问以下诊断接口：

- `GET /health/config`：查看当前服务进程实际读取到的脱敏配置。
- `GET /health/embeddings`：主动测试一次 SiliconFlow embeddings，区分是密钥问题、额度/限流问题，还是网络/base_url 问题。

## 📡 核心 API 端点概览

| 接口类型 | 路由                    | 描述                                     |
| :------- | :---------------------- | :--------------------------------------- |
| `GET`  | `/` 及 `/app`       | 呈现前端静态应用 UI                      |
| `GET`  | `/health`             | 服务探针及健康检查                       |
| `POST` | `/api/content/upload` | 接受 PDF 文件上传，调用 PyMuPDF 并入库   |
| `POST` | `/api/content/store`  | 存储普通文字及 URL 链接并解析提取        |
| `POST` | `/api/chat/stream`    | 多轮混合式智能对话 (SSE 事件流输出)      |
| `POST` | `/api/search`         | 基于问题进行本地文本片段向量搜索         |
| `GET`  | `/api/notes`          | 分页拉取数据库已存放的原始结构化笔记卡片 |

## 📄 License

MIT
