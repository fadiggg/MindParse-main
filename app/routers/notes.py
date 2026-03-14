"""
笔记查看路由 — 从 PostgreSQL notes 表读取
"""
from fastapi import APIRouter, HTTPException
from app.schemas import NoteItem, NotesListResponse
from app.core.note_store import get_note_store_manager

router = APIRouter(prefix="/api/notes", tags=["笔记管理"])


@router.get("", response_model=NotesListResponse, summary="查看全部笔记")
async def list_notes():
    """
    从 PostgreSQL 获取全部笔记列表，按创建时间倒序排列。
    返回每条笔记的 note_id、来源、学科标签、总结和正文。
    """
    mgr = get_note_store_manager()
    rows = await mgr.get_all_notes()

    notes = [
        NoteItem(
            note_id=row["note_id"],
            source=row.get("source", ""),
            subjects=row.get("subjects", ""),
            summary=row.get("summary", ""),
            content=row.get("content", ""),
            created_at=row["created_at"].isoformat() if row.get("created_at") else None,
        )
        for row in rows
    ]

    return NotesListResponse(notes=notes, total=len(notes))


@router.get("/{note_id}", response_model=NoteItem, summary="查看单条笔记")
async def get_note(note_id: str):
    """
    按 note_id 查询单条笔记详情。
    """
    mgr = get_note_store_manager()
    row = await mgr.get_note_by_id(note_id)

    if not row:
        raise HTTPException(status_code=404, detail=f"笔记 {note_id} 不存在")

    return NoteItem(
        note_id=row["note_id"],
        source=row.get("source", ""),
        subjects=row.get("subjects", ""),
        summary=row.get("summary", ""),
        content=row.get("content", ""),
        created_at=row["created_at"].isoformat() if row.get("created_at") else None,
    )
