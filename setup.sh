#!/usr/bin/env bash
# ───────────────────────────────────────────────────
# AI 多维分析系统 — 一键初始化脚本
# ───────────────────────────────────────────────────
set -euo pipefail

# ─── 颜色定义 ─────────────────────────────────────
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

info()    { echo -e "${CYAN}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[  OK]${NC}  $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
fail()    { echo -e "${RED}[FAIL]${NC}  $*"; exit 1; }

# ─── 1. 环境检查 ──────────────────────────────────
info "检查运行环境..."

# Python
if command -v python3 &>/dev/null; then
    PY_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    success "Python $PY_VERSION"
else
    fail "未找到 python3，请先安装 Python >= 3.13"
fi

# uv
if command -v uv &>/dev/null; then
    UV_VERSION=$(uv --version 2>&1 | head -1)
    success "uv: $UV_VERSION"
else
    warn "未找到 uv，正在安装..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
    success "uv 安装完成"
fi

# PostgreSQL
if command -v psql &>/dev/null; then
    PG_VERSION=$(psql --version 2>&1 | awk '{print $3}')
    success "PostgreSQL $PG_VERSION"
else
    fail "未找到 psql，请先安装 PostgreSQL"
fi

echo ""

# ─── 2. 安装 Python 依赖 ──────────────────────────
info "安装 Python 依赖..."
uv sync
success "Python 依赖安装完成"
echo ""

# ─── 3. 环境变量配置 ──────────────────────────────
if [ ! -f .env ]; then
    info "未检测到 .env 文件，从 .env.example 创建..."
    cp .env.example .env
    warn "请编辑 .env 文件，填入必要的 API Key 和数据库配置"
    warn "  文件路径: $(pwd)/.env"
    echo ""
    read -rp "$(echo -e "${YELLOW}填写完成后按 Enter 继续，或按 Ctrl+C 退出...${NC}")" _
else
    success ".env 文件已存在"
fi

# 加载环境变量
set -a
source .env
set +a
echo ""

# ─── 4. 数据库初始化 ──────────────────────────────
DB_NAME="${POSTGRES_DB:-learning_sources}"
DB_USER="${POSTGRES_USER:-postgres}"
DB_HOST="${POSTGRES_HOST:-localhost}"
DB_PORT="${POSTGRES_PORT:-5432}"

info "检查数据库 '$DB_NAME' ..."

# 检查数据库是否存在
if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -lqt 2>/dev/null | cut -d \| -f 1 | grep -qw "$DB_NAME"; then
    success "数据库 '$DB_NAME' 已存在"
else
    info "创建数据库 '$DB_NAME' ..."
    createdb -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" "$DB_NAME" 2>/dev/null || fail "创建数据库失败，请检查 PostgreSQL 配置"
    success "数据库 '$DB_NAME' 创建成功"
fi

# 确保 pgvector 扩展已安装
info "启用 pgvector 扩展..."
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" \
    -c "CREATE EXTENSION IF NOT EXISTS vector;" 2>/dev/null \
    && success "pgvector 扩展已启用" \
    || warn "无法自动启用 pgvector 扩展，请手动执行: CREATE EXTENSION IF NOT EXISTS vector;"

echo ""

# ─── 5. 启动服务 ──────────────────────────────────
echo -e "${GREEN}════════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ 初始化完成！${NC}"
echo -e "${GREEN}════════════════════════════════════════════${NC}"
echo ""
echo -e "  启动开发服务器:  ${CYAN}uv run uvicorn app.main:app --reload${NC}"
echo -e "  API 文档:        ${CYAN}http://127.0.0.1:8000/docs${NC}"
echo ""

read -rp "$(echo -e "${CYAN}是否立即启动服务？[Y/n] ${NC}")" START_NOW
START_NOW="${START_NOW:-Y}"

if [[ "$START_NOW" =~ ^[Yy]$ ]]; then
    info "启动 FastAPI 服务..."
    echo ""
    uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
else
    info "跳过启动。稍后可运行: uv run uvicorn app.main:app --reload"
fi
