# MindParse (智析)

基于 LangGraph + FastAPI + PGVector 的智能学习助手，支持文本、URL、PDF 入库，多轮对话与语义检索。

[![CI](https://github.com/fadiggg/MindParse-main/actions/workflows/ci.yml/badge.svg)](https://github.com/fadiggg/MindParse-main/actions/workflows/ci.yml)
[![CD](https://github.com/fadiggg/MindParse-main/actions/workflows/cd.yml/badge.svg)](https://github.com/fadiggg/MindParse-main/actions/workflows/cd.yml)

## 核心能力

- 内容入库：支持普通文本、URL、PDF。
- 向量检索：基于 PGVector 做语义召回。
- 关系存储：笔记同步落库到 PostgreSQL 表。
- 智能对话：按意图自动走闲聊或 RAG，并支持 SSE 流式返回。
- 健康诊断：提供配置与 embedding 连通性检查接口。

## 项目结构

```text
MindParse-main/
├── app/
│   ├── main.py                 # FastAPI 入口
│   ├── config.py               # 配置读取（.env）
│   ├── dependencies.py         # 生命周期与依赖初始化
│   ├── routers/
│   │   ├── content.py          # 内容存储与 PDF 上传
│   │   ├── chat.py             # 对话与 SSE
│   │   └── notes.py            # 笔记查询
│   ├── workflows/
│   │   ├── content_store.py    # 内容处理链路
│   │   └── conversation.py     # 对话链路
│   └── core/
│       ├── vector_store.py     # 向量库封装
│       └── note_store.py       # 笔记表封装
├── frontend/                   # 前端页面与脚本
├── tests/                      # 测试目录
├── .github/workflows/          # CI/CD 工作流
├── Dockerfile                  # 容器构建
└── pyproject.toml              # 项目依赖
```

## 环境要求

- Python 3.13+
- uv（推荐）
- PostgreSQL 15+（已安装 pgvector 扩展）

## 快速开始

### 1. 安装依赖

```bash
uv sync
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

至少需要配置：

- SILICONFLOW_API_KEY
- POSTGRES_PASSWORD
- 其他 PostgreSQL 连接项（按你的本机环境调整）

### 3. 初始化数据库

```sql
CREATE DATABASE learning_sources;
\c learning_sources
CREATE EXTENSION IF NOT EXISTS vector;
```

### 4. 启动服务

```bash
uv run uvicorn app.main:app --reload
```

访问：

- 首页：http://127.0.0.1:8000/
- 工作台：http://127.0.0.1:8000/app
- Swagger：http://127.0.0.1:8000/docs

## API 使用示例

### 存储文本/URL

```bash
curl -X POST "http://127.0.0.1:8000/api/content/store" \
	-H "Content-Type: application/json" \
	-d '{"input_message":"https://example.com"}'
```

### 上传 PDF

```bash
curl -X POST "http://127.0.0.1:8000/api/content/upload" \
	-F "file=@example.pdf"
```

### 发起对话（非流式）

```bash
curl -X POST "http://127.0.0.1:8000/api/chat" \
	-H "Content-Type: application/json" \
	-d '{"message":"总结一下我上传的内容","history":[]}'
```

### 发起对话（SSE 流式）

```bash
curl -N -X POST "http://127.0.0.1:8000/api/chat/stream" \
	-H "Content-Type: application/json" \
	-d '{"message":"继续讲重点","history":[]}'
```

### 健康检查

- GET /health
- GET /health/config
- GET /health/embeddings

### 启动自检脚本

用于启动后快速确认是否是正确进程、正确配置、且 embeddings 可用。

执行方式：

```bash
chmod +x scripts/startup_self_check.sh
./scripts/startup_self_check.sh
```

如果服务不是默认地址，可传入 base URL：

```bash
./scripts/startup_self_check.sh http://127.0.0.1:8000
```

自检会覆盖以下项目：

1. /health 可访问性
2. openapi.json 是否包含 /health/config 和 /health/embeddings
3. /health/config 是否读取到 siliconflow_api_key
4. /health/embeddings 是否返回成功

## GitHub Actions

已内置两条工作流：

- CI：[.github/workflows/ci.yml](.github/workflows/ci.yml)
	- 触发：push / pull_request 到 main
	- 执行：依赖安装、语法检查、pytest
- CD：[.github/workflows/cd.yml](.github/workflows/cd.yml)
	- 触发：push 到 main 或手动触发
	- 执行：构建并推送镜像到 GHCR
	- 可选：若配置 DEPLOY_WEBHOOK_URL，则自动触发外部部署

### 需要配置的 GitHub Secrets

- DEPLOY_WEBHOOK_URL（可选，用于触发 Render/Railway/Fly.io 等平台部署）

## 分支保护与协作规范

- PR 模板：[.github/pull_request_template.md](.github/pull_request_template.md)
- Code Owners：[.github/CODEOWNERS](.github/CODEOWNERS)
- 分支保护指南：[.github/branch-protection-guide.md](.github/branch-protection-guide.md)

建议在仓库 Settings 中为 main 开启：

- 必须通过 PR 合并
- 至少 1 个审批
- 必须通过状态检查（Lint & Test）
- 必须解决所有 review 对话
- 启用 Code Owners 审核

## 故障排查

### 1) embeddings 鉴权失败（401）

检查项：

1. SILICONFLOW_API_KEY 是否正确（无多余空格/引号）。
2. SILICONFLOW_BASE_URL 是否与 key 对应（默认 https://api.siliconflow.cn/v1/）。
3. 修改 .env 后是否重启服务。

### 2) 本地可跑但 CI 失败

检查项：

1. Python 版本是否为 3.13+。
2. 是否提交了最新 uv.lock。
3. 是否引入了未声明依赖。

## License

MIT
