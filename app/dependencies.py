"""
共享依赖 — VectorStoreManager 单例、NoteStoreManager 初始化 & FastAPI lifespan
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config import settings
from app.core.vector_store import VectorStoreManager
from app.core.note_store import get_note_store_manager

# ─── 全局单例 ──────────────────────────────────
_vector_store_manager: VectorStoreManager | None = None


def get_vector_store_manager() -> VectorStoreManager:
    """获取 VectorStoreManager 单例, 使用配置中心的值"""
    global _vector_store_manager
    if _vector_store_manager is None:
        _vector_store_manager = VectorStoreManager(
            user=settings.postgres_user,
            password=settings.postgres_password,
            host=settings.postgres_host,
            port=settings.postgres_port,
            database=settings.postgres_db,
            table_name=settings.table_name,
            vector_size=settings.vector_size,
            model_name=settings.embedding_model_name,
        )
    return _vector_store_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan — 启动时初始化向量库和笔记表，关闭时清理"""
    # 初始化向量库
    manager = get_vector_store_manager()
    await manager.init_store()
    print("✅ VectorStoreManager 初始化完成")

    # 初始化笔记表
    note_mgr = get_note_store_manager()
    await note_mgr.init_table()

    yield

    # 清理
    await note_mgr.close()
    print("🛑 应用关闭，清理资源")
