"""
笔记数据库管理 — 普通 PostgreSQL 表，通过 note_id 与向量库关联
"""
from datetime import datetime
from app.config import settings

class NoteStoreManager:
    """管理 notes 表的 CRUD 操作（使用 asyncpg 直连）"""

    def __init__(
        self,
        user: str | None = None,
        password: str | None = None,
        host: str | None = None,
        port: str | None = None,
        database: str | None = None,
    ):
        self.user = user or settings.postgres_user
        self.password = password or settings.postgres_password
        self.host = host or settings.postgres_host
        self.port = port or settings.postgres_port
        self.database = database or settings.postgres_db
        self._pool = None

    async def _get_pool(self):
        """获取/创建连接池"""
        if self._pool is None:
            import asyncpg
            self._pool = await asyncpg.create_pool(
                user=self.user,
                password=self.password,
                host=self.host,
                port=int(self.port),
                database=self.database,
                min_size=1,
                max_size=5,
            )
        return self._pool

    async def init_table(self):
        """创建 notes 表（如果不存在）"""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    note_id    TEXT PRIMARY KEY,
                    source     TEXT NOT NULL DEFAULT '',
                    subjects   TEXT NOT NULL DEFAULT '',
                    summary    TEXT NOT NULL DEFAULT '',
                    content    TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            print("✅ notes 表已就绪")

    async def save_note(
        self,
        note_id: str,
        source: str,
        subjects: str,
        summary: str,
        content: str,
    ):
        """保存一条笔记"""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO notes (note_id, source, subjects, summary, content)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (note_id) DO UPDATE SET
                    source   = EXCLUDED.source,
                    subjects = EXCLUDED.subjects,
                    summary  = EXCLUDED.summary,
                    content  = EXCLUDED.content;
                """,
                note_id, source, subjects, summary, content,
            )
            print(f"📝 笔记已保存: {note_id}")

    async def get_all_notes(self):
        """查询全部笔记（按创建时间倒序）"""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT note_id, source, subjects, summary, content, created_at "
                "FROM notes ORDER BY created_at DESC;"
            )
            return [dict(row) for row in rows]

    async def get_note_by_id(self, note_id: str):
        """按 note_id 查询单条笔记"""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT note_id, source, subjects, summary, content, created_at "
                "FROM notes WHERE note_id = $1;",
                note_id,
            )
            return dict(row) if row else None

    async def close(self):
        """关闭连接池"""
        if self._pool:
            await self._pool.close()
            self._pool = None


# ─── 全局单例 ──────────────────────────────────
_note_store_manager: NoteStoreManager | None = None


def get_note_store_manager() -> NoteStoreManager:
    """获取 NoteStoreManager 单例"""
    global _note_store_manager
    if _note_store_manager is None:
        _note_store_manager = NoteStoreManager()
    return _note_store_manager
