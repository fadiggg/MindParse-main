"""
AI 多维分析系统 — FastAPI 入口
"""
import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from openai import APIConnectionError, AuthenticationError, RateLimitError
from langchain_siliconflow.embeddings import SiliconFlowEmbeddings

from app.config import settings
from app.dependencies import lifespan
from app.routers import content, chat, notes

app = FastAPI(
    title="AI 多维分析系统",
    description="基于 LangGraph 的智能内容存储、对话与向量检索 API",
    version="0.2.0",
    lifespan=lifespan,
)

# ─── CORS 中间件 ───────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── 注册 API 路由 ─────────────────────────────────
app.include_router(content.router)
app.include_router(chat.router)
app.include_router(notes.router)

# ─── 静态文件服务 ──────────────────────────────────
# 此时 main.py 在 app/ 目录下，而 frontend 在根目录下
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", tags=["页面"], include_in_schema=False)
async def serve_landing():
    """返回产品着陆页"""
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.get("/app", tags=["页面"], include_in_schema=False)
async def serve_app():
    """返回应用主页"""
    return FileResponse(os.path.join(FRONTEND_DIR, "app.html"))


@app.get("/health", tags=["健康检查"])
async def health_check():
    """健康检查端点"""
    return {"status": "ok", "message": "AI 多维分析系统运行中"}


def _mask_secret(secret: str) -> dict:
    cleaned = (secret or "").strip().strip('"').strip("'")
    return {
        "present": bool(cleaned),
        "length": len(cleaned),
        "preview": f"{cleaned[:6]}...{cleaned[-4:]}" if len(cleaned) >= 10 else "",
    }


@app.get("/health/config", tags=["健康检查"])
async def health_config():
    """返回当前进程读取到的关键配置（脱敏后）。"""
    return {
        "status": "ok",
        "config": {
            "model_name": settings.model_name,
            "embedding_model_name": settings.embedding_model_name,
            "base_url": settings.base_url,
            "siliconflow_base_url": settings.siliconflow_base_url,
            "api_key": _mask_secret(settings.api_key),
            "deepseek_api_key": _mask_secret(settings.deepseek_api_key),
            "siliconflow_api_key": _mask_secret(settings.siliconflow_api_key),
            "postgres_host": settings.postgres_host,
            "postgres_port": settings.postgres_port,
            "postgres_db": settings.postgres_db,
            "table_name": settings.table_name,
        },
    }


@app.get("/health/embeddings", tags=["健康检查"])
async def health_embeddings_check():
    """主动测试一次 SiliconFlow embeddings，用于排查 key/base_url/额度问题。"""
    raw_key = settings.siliconflow_api_key or settings.api_key
    cleaned_key = (raw_key or "").strip().strip('"').strip("'")
    base_url = (settings.siliconflow_base_url or "https://api.siliconflow.cn/v1/").strip()

    if not cleaned_key:
        return {
            "status": "error",
            "stage": "config",
            "message": "未读取到 SILICONFLOW_API_KEY。",
            "details": {
                "siliconflow_base_url": base_url,
                "siliconflow_api_key": _mask_secret(raw_key or ""),
            },
        }

    try:
        embeddings = SiliconFlowEmbeddings(
            model=settings.embedding_model_name,
            siliconflow_api_key=cleaned_key,
            base_url=base_url,
        )
        vector = await embeddings.aembed_query("health check")
        return {
            "status": "ok",
            "stage": "embeddings",
            "message": "SiliconFlow embeddings 调用成功。",
            "details": {
                "siliconflow_base_url": base_url,
                "siliconflow_api_key": _mask_secret(cleaned_key),
                "embedding_model_name": settings.embedding_model_name,
                "vector_size": len(vector),
            },
        }
    except AuthenticationError as e:
        return {
            "status": "error",
            "stage": "embeddings",
            "message": "SiliconFlow 鉴权失败：key 无效、被禁用，或与 base_url 不匹配。",
            "error_type": "authentication_error",
            "details": {
                "siliconflow_base_url": base_url,
                "siliconflow_api_key": _mask_secret(cleaned_key),
                "embedding_model_name": settings.embedding_model_name,
                "exception": str(e),
            },
        }
    except RateLimitError as e:
        return {
            "status": "error",
            "stage": "embeddings",
            "message": "SiliconFlow 请求被限流，或账户额度不足。",
            "error_type": "rate_limit_or_quota",
            "details": {
                "siliconflow_base_url": base_url,
                "siliconflow_api_key": _mask_secret(cleaned_key),
                "embedding_model_name": settings.embedding_model_name,
                "exception": str(e),
            },
        }
    except APIConnectionError as e:
        return {
            "status": "error",
            "stage": "embeddings",
            "message": "无法连接到 SiliconFlow，请检查 base_url、网络或服务器出口。",
            "error_type": "connection_error",
            "details": {
                "siliconflow_base_url": base_url,
                "siliconflow_api_key": _mask_secret(cleaned_key),
                "embedding_model_name": settings.embedding_model_name,
                "exception": str(e),
            },
        }
    except Exception as e:
        return {
            "status": "error",
            "stage": "embeddings",
            "message": "SiliconFlow embeddings 检查失败。",
            "error_type": "unknown_error",
            "details": {
                "siliconflow_base_url": base_url,
                "siliconflow_api_key": _mask_secret(cleaned_key),
                "embedding_model_name": settings.embedding_model_name,
                "exception": str(e),
            },
        }


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
