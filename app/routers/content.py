"""
内容存储路由 — 调用 content_store 工作流（支持文本、URL、PDF）
后台异步处理，API 立即返回，不阻塞前端
"""
import os
import asyncio
import shutil
import tempfile
import traceback
from openai import AuthenticationError
from fastapi import APIRouter, UploadFile, File
from app.schemas import ContentStoreRequest, ContentStoreResponse
from app.workflows.content_store import chain_input

router = APIRouter(prefix="/api/content", tags=["内容存储"])


async def _run_workflow(params: dict, label: str = "内容"):
    """在后台运行 LangGraph 工作流，不阻塞 HTTP 响应"""
    try:
        result = await chain_input.ainvoke(params)
        output = result.get("output")
        note_id = result.get("note_id", "")
        summary = output.summary if output else ""
        print(f"✅ [{label}] 后台处理完成 — note_id={note_id}, summary={summary}")
    except AuthenticationError as e:
        print(f"❌ [{label}] 鉴权失败: {e}")
        print("👉 请检查 .env 中的 SILICONFLOW_API_KEY 是否有效，并与 SILICONFLOW_BASE_URL 对应。")
        traceback.print_exc()
    except RuntimeError as e:
        print(f"❌ [{label}] 后台处理失败: {e}")
        if "SILICONFLOW_API_KEY" in str(e):
            print("👉 请更新 .env 的 SILICONFLOW_API_KEY，重启服务后重试上传。")
        traceback.print_exc()
    except Exception as e:
        print(f"❌ [{label}] 后台处理失败: {e}")
        traceback.print_exc()


async def _run_pdf_workflow(params: dict, tmp_path: str, tmp_dir: str, label: str):
    """PDF 专用后台任务：处理完后清理临时文件"""
    try:
        await _run_workflow(params, label)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/store", response_model=ContentStoreResponse, summary="存储文本/URL")
async def store_content(req: ContentStoreRequest):
    """
    接收文本或 URL，立即返回，后台异步执行 LangGraph 工作流：
    - 内容分类（文本 / URL）
    - URL 抓取 & 格式化
    - 学科标签识别
    - 向量存储 + 笔记同步存储
    """
    # 后台启动工作流，不等待完成
    asyncio.create_task(
        _run_workflow({"input_message": req.input_message}, f"文本/URL: {req.input_message[:40]}")
    )

    return ContentStoreResponse(
        success=True,
        message="已接收，正在后台处理中...",
    )


@router.post("/upload", response_model=ContentStoreResponse, summary="上传 PDF 文件")
async def upload_pdf(file: UploadFile = File(...)):
    """
    接收 PDF 文件上传，立即返回，后台异步处理：
    - PDF 文本提取
    - 格式化为结构化笔记
    - 学科标签识别
    - 向量存储 + 笔记同步存储
    """
    if not file.filename.lower().endswith(".pdf"):
        return ContentStoreResponse(
            success=False,
            message="仅支持 PDF 文件格式",
        )

    # 保存到临时文件（后台任务完成后清理）
    tmp_dir = tempfile.mkdtemp()
    tmp_path = os.path.join(tmp_dir, file.filename)
    content = await file.read()
    with open(tmp_path, "wb") as f:
        f.write(content)

    # 后台启动工作流
    asyncio.create_task(
        _run_pdf_workflow(
            {"input_message": file.filename, "file_path": tmp_path},
            tmp_path, tmp_dir,
            f"PDF: {file.filename}",
        )
    )

    return ContentStoreResponse(
        success=True,
        message=f"PDF '{file.filename}' 已接收，正在后台处理中...",
    )
