"""
对话路由 — 调用 conversation 工作流（含 SSE 流式输出）
"""
import json
from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse
from langchain.messages import HumanMessage, AIMessage
from app.schemas import ChatRequest, ChatResponse, ChatMessage
from app.workflows.conversation import chain_llm

router = APIRouter(prefix="/api/chat", tags=["对话"])


def _build_history(history: list[ChatMessage]):
    """将前端传入的历史消息列表转换为 LangChain 消息对象"""
    messages = []
    for msg in history:
        if msg.role == "user":
            messages.append(HumanMessage(content=msg.content))
        else:
            messages.append(AIMessage(content=msg.content))
    return messages


@router.post("", response_model=ChatResponse, summary="对话")
async def chat(req: ChatRequest):
    """
    接收用户消息 + 历史对话，通过 LangGraph 对话工作流处理：
    - 意图识别（检索问答 / 闲聊）
    - 向量检索增强（如需要）
    - 返回 AI 回复
    """
    lc_history = _build_history(req.history)
    initial_state = {
        "usr_input": req.message,
        "messages": lc_history,
    }

    result = await chain_llm.ainvoke(initial_state)

    # 提取最终回复
    all_messages = result.get("messages", [])
    reply = ""
    chat_messages: list[ChatMessage] = []

    for m in all_messages:
        if hasattr(m, "content") and m.content:
            role = "assistant" if isinstance(m, AIMessage) else "user"
            chat_messages.append(ChatMessage(role=role, content=m.content))
            if isinstance(m, AIMessage):
                reply = m.content  # 取最后一条 AI 消息作为回复

    return ChatResponse(reply=reply, messages=chat_messages)


@router.post("/stream", summary="流式对话 (SSE)")
async def chat_stream(req: ChatRequest):
    """
    SSE 流式输出对话结果，前端可通过 EventSource 接收逐步生成的回复。
    """
    lc_history = _build_history(req.history)
    initial_state = {
        "usr_input": req.message,
        "messages": lc_history,
    }

    async def event_generator():
        async for event in chain_llm.astream_events(initial_state, version="v2"):
            kind = event.get("event")
            # 只推送最终回复的 LLM token 流，跳过意图分类节点的中间输出
            if kind == "on_chat_model_stream":
                # 通过 name 或 tags 过滤掉 condition_classify 节点的输出
                parent_ids = event.get("parent_ids", [])
                node_name = event.get("name", "")
                tags = event.get("tags", [])

                # 跳过意图分类节点（condition_classify 调用的 LLM）
                is_classify = any("condition_classify" in str(t) for t in tags)
                if is_classify:
                    continue

                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    yield {
                        "event": "token",
                        "data": json.dumps(
                            {"content": chunk.content}, ensure_ascii=False
                        ),
                    }
        # 发送结束信号
        yield {"event": "done", "data": "{}"}

    return EventSourceResponse(event_generator())
