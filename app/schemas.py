"""
Pydantic 数据模型 — 统一管理 API 请求与响应的结构
"""
from pydantic import BaseModel, Field
from typing import Optional


# ──────────────────────────────────────────────
# 内容存储 (Content Store)
# ──────────────────────────────────────────────
class ContentStoreRequest(BaseModel):
    """内容存储请求 — 接收一段文本或 URL"""
    input_message: str = Field(..., description="待存储的文本内容或 URL 链接")


class ContentStoreResponse(BaseModel):
    """内容存储响应"""
    success: bool = Field(default=True, description="是否成功")
    summary: str = Field(default="", description="内容概要")
    subjects: list[str] = Field(default_factory=list, description="学科标签")
    source: str = Field(default="", description="来源")
    note_id: str = Field(default="", description="笔记 ID")
    message: str = Field(default="", description="附加信息")


# ──────────────────────────────────────────────
# 对话 (Chat)
# ──────────────────────────────────────────────
class ChatMessage(BaseModel):
    """历史对话消息"""
    role: str = Field(..., description="消息角色: user / assistant")
    content: str = Field(..., description="消息内容")


class ChatRequest(BaseModel):
    """对话请求"""
    message: str = Field(..., description="用户输入的消息")
    history: list[ChatMessage] = Field(default_factory=list, description="历史对话记录")


class ChatResponse(BaseModel):
    """对话响应"""
    reply: str = Field(..., description="AI 回复内容")
    messages: list[ChatMessage] = Field(default_factory=list, description="完整对话记录")


# ──────────────────────────────────────────────
# 笔记 (Notes)
# ──────────────────────────────────────────────
class NoteItem(BaseModel):
    """单条笔记"""
    note_id: str = Field(..., description="笔记 ID")
    source: str = Field(default="", description="来源")
    subjects: str = Field(default="", description="学科标签")
    summary: str = Field(default="", description="内容概要")
    content: str = Field(default="", description="笔记正文")
    created_at: Optional[str] = Field(default=None, description="创建时间")


class NotesListResponse(BaseModel):
    """笔记列表响应"""
    notes: list[NoteItem] = Field(default_factory=list, description="笔记列表")
    total: int = Field(default=0, description="笔记总数")
