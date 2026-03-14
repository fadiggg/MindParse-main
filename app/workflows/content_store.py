"""
内容存储工作流 — 支持文本、URL、PDF 输入
"""
from langchain_core.documents import Document
from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict, Literal
import os
import uuid
from langchain.messages import SystemMessage, HumanMessage
from langchain_community.document_loaders import WebBaseLoader
import validators
from pydantic import BaseModel, Field
from langsmith import traceable

from app.llm.provider import model
from app.core.vector_store import VectorStoreManager
from app.core.note_store import get_note_store_manager
from app.dependencies import get_vector_store_manager

os.environ["USER_AGENT"] = "MyBot/1.0"


def _clip_text_for_llm(text: str, max_chars: int) -> str:
    """防止超长输入触发模型上下文限制，保留头尾关键信息。"""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text

    head = int(max_chars * 0.7)
    tail = max_chars - head
    return (
        text[:head]
        + "\n\n[... 内容过长，已自动省略中间部分以适配模型上下文限制 ...]\n\n"
        + text[-tail:]
    )


class Output(BaseModel):
    subs: list[str] = Field(description="学科标签列表")
    summary: str = Field(description="内容总结")


class State(TypedDict):
    input_message: str
    file_path: str          # PDF 文件临时路径
    messages: str
    kind: Literal["url", "text", "pdf", "", None]
    content: str
    source: str
    docs: list[Document]
    output: Output
    note_id: str            # 笔记 ID（贯穿全流程）


def classify_content(state: State):
    """对输入内容进行分类"""
    content = state["input_message"]
    file_path = state.get("file_path", "")

    # PDF 文件上传
    if file_path and file_path.lower().endswith(".pdf"):
        return {
            "kind": "pdf",
            "source": os.path.basename(file_path),
            "file_path": file_path,
        }
    # URL
    elif validators.url(content):
        return {
            "input_message": state["input_message"],
            "kind": "url",
            "source": state["input_message"],
        }
    # 纯文本
    elif content:
        return {
            "content": state["input_message"],
            "kind": "text",
            "source": "文本输入",
        }
    else:
        return {"kind": None}


def read_url(state: State):
    """读取 URL 链接内容"""
    loader = WebBaseLoader(state["input_message"])
    docs = loader.load()
    if isinstance(docs, list):
        content_text = "\n".join([doc.page_content for doc in docs])
    else:
        content_text = str(docs)
    return {"content": content_text, "source": state["source"]}


def read_pdf(state: State):
    """读取 PDF 文件内容"""
    import pymupdf

    file_path = state["file_path"]
    doc = pymupdf.open(file_path)
    pages = []
    for page in doc:
        pages.append(page.get_text())
    doc.close()
    content_text = "\n".join(pages)
    return {"content": content_text, "source": state["source"]}


def format_content(state: State):
    """将内容整理成规范的 markdown 格式"""
    prompt = """### 角色
    你是一名文章学习概括总结助手，能够帮助用户整理文章生成结构化笔记，让他们解放双手。

    ### 技能
    1. 仔细阅读文章内容，初步理清结构。
    2. 思考如何展示给用户，形成结构化逻辑。
    3. 最终输出结构化笔记内容，要忠于原文，内容尽可能讲解详实。
    4. 内容不要过于精简，损失字数不得超过80%导致信息缺失。
    5. 如果内容为英文，最终输出笔记为中文

    ### 限制
    1. 你只需要输出笔记结果，不要输出其他内容。
    2. 不要有"好的，我已为您生成"之类的话语，直接给出笔记内容。
    3. 笔记内容忠于用户输入。"""
    # 对超长 PDF 文本做裁剪，避免超过模型上下文窗口
    content_for_llm = _clip_text_for_llm(state["content"], max_chars=32000)
    msg = model.invoke(
        [SystemMessage(content=prompt), HumanMessage(content=content_for_llm)]
    )
    return {"messages": msg.content, "source": state["source"]}


def route_state(state: State):
    """判断输入文本类型"""
    kind = state["kind"]
    if kind == "text":
        return ["text", "subject_judege"]
    elif kind == "pdf":
        return "pdf"
    else:
        return kind


def subject_judege(state: State):
    """辨认学科归属"""
    prompt = """
    # 角色
    你是一个高效的智能总结助手，能够读取用户输入的内容，同时对内容进行精炼重点的概括与学科标签的提取。

    ## 技能
    ### 技能 1： 概括内容
    对用户输入的内容进行内容概括，要求总结的结果精炼重点，能够很好地概括全文，最终输出不超过5个字。

    ### 技能2：匹配唯一学科标签
    1. 从知识库中挑选出一个最符合输入内容的标签并作为 `subs` 列表输出。
    2. 不得出现擅自编造的标签，也不要有任何解释语言。
    3. 输出的标签必须和知识库检索结果完全一样。
    4. 一级学科名称知识库如下：
    哲学
    理论经济学
    应用经济学
    法学
    政治学
    社会学
    民族学
    马克思主义理论
    公安学
    教育学
    心理学
    体育学
    中国语言文学
    外国语言文学
    新闻传播学
    考古学
    中国史
    世界史
    数学
    物理学
    化学
    天文学
    地理学
    大气科学
    海洋科学
    地球物理学
    地质学
    生物学
    系统科学
    科学技术史
    生态学
    统计学
    力学
    机械工程
    光学工程
    仪器科学与技术
    材料科学与工程
    冶金工程
    动力工程及工程热物理
    电气工程
    电子科学与技术
    信息与通信工程
    控制科学与工
    计算机科学与技术
    建筑学
    土木工程
    水利工程
    测绘科学与技术
    化学工程与技术
    地质资源与地质工程
    矿业工程
    石油与天然气工程
    纺织科学与工程
    轻工技术与工程
    交通运输工程
    船舶与海洋工程
    航空宇航科学与技术
    兵器科学与技术
    核科学与技术
    农业工程
    林业工程
    环境科学与工程
    生物医学工程
    食品科学与工程
    城乡规划学
    风景园林学
    软件工程
    生物工程
    安全科学与工程
    公安技术
    网络空间安全
    作物学
    园艺学
    农业资源与环境
    植物保护
    畜牧学
    兽医学
    林学
    水产
    草学
    基础医学
    临床医学
    口腔医学
    公共卫生与预防医学
    中医学
    中西医结合
    药学
    中药学
    特种医学
    医学技术
    护理学
    军事思想及军事历史
    战略学
    战役学
    战术学
    军队指挥学
    军制学
    军队政治工作学
    军事后勤学
    军事装备学
    军事训练学
    管理科学与工程
    工商管理
    农林经济管理
    公共管理
    图书情报与档案管理
    物流管理与工程类
    工业工程类
    电子商务类
    旅游管理类
    艺术学理论
    音乐与舞蹈学
    戏剧与影视学
    美术学
    设计学
    集成电路科学与工程
    国家安全学

    ## 限制:
    - 只处理与读取和存储用户输入内容以及概括内容相关的任务，拒绝回答无关话题。
    - 输出的概括内容不能超过5个字。
    - 标签只输出知识库中的标签。
    - 不得出现知识库以外擅自编造的标签
    - 输出结果不要有任何解释语言。
    - 请直接返回 JSON 格式，不要包含任何前导或后继的输出。"""
    model_struct = model.with_structured_output(Output, method="json_mode")
    # 学科识别只需要核心内容，使用更短裁剪上限降低失败概率
    content_for_llm = _clip_text_for_llm(state["content"], max_chars=12000)
    res = model_struct.invoke(
        [SystemMessage(content=prompt), HumanMessage(content=content_for_llm)]
    )
    return {"output": res, "content": state["content"]}


@traceable(name="vector_store_node")
async def vector_store(state: State):
    """存储文档数据 — 同时写入向量库和笔记表"""
    msg = state.get("messages")
    spliter = VectorStoreManager.get_splitter()

    @traceable(name="RecursiveCharacterTextSplitter")
    def split_text(text):
        return spliter.create_documents([text])

    docs = split_text(msg)
    noteid = state.get("note_id") or str(uuid.uuid4())
    for _, chunk in enumerate(docs):
        chunk.metadata["source"] = state["source"]
        chunk.metadata["note_id"] = noteid
        chunk.metadata["subjects"] = state["output"].subs

    # ① 向量库存储（使用全局单例，确保配置一致）
    manager = get_vector_store_manager()
    await manager.add_documents(docs)

    # ② 同步写入笔记表
    try:
        note_mgr = get_note_store_manager()
        subjects_str = ",".join(state["output"].subs) if state["output"].subs else ""
        summary_str = state["output"].summary if state["output"].summary else ""
        await note_mgr.save_note(
            note_id=noteid,
            source=state["source"],
            subjects=subjects_str,
            summary=summary_str,
            content=msg,
        )
        print(f"✅ 笔记已同步写入 SQL: {noteid}")
    except Exception as e:
        import traceback
        print(f"❌ 笔记写入 SQL 失败: {e}")
        traceback.print_exc()
        raise

    return {"note_id": noteid}


# ─── 构建 LangGraph 工作流 ──────────────────────
workflow_input = StateGraph(State)
workflow_input.add_node("classify", classify_content)
workflow_input.add_node("read_url", read_url)
workflow_input.add_node("read_pdf", read_pdf)
workflow_input.add_node("format_content", format_content)
workflow_input.add_node("subject_judege", subject_judege)
workflow_input.add_node("vector_store", vector_store)

workflow_input.add_edge(START, "classify")
workflow_input.add_conditional_edges(
    "classify",
    route_state,
    {
        "url": "read_url",
        "pdf": "read_pdf",
        "text": "format_content",
        "subject_judege": "subject_judege",
        None: END,
    },
)
# URL → 格式化 + 学科判断
workflow_input.add_edge("read_url", "format_content")
workflow_input.add_edge("read_url", "subject_judege")
# PDF → 格式化 + 学科判断
workflow_input.add_edge("read_pdf", "format_content")
workflow_input.add_edge("read_pdf", "subject_judege")
# 格式化 + 学科判断 → 向量存储
workflow_input.add_edge("format_content", "vector_store")
workflow_input.add_edge("subject_judege", "vector_store")
workflow_input.add_edge("vector_store", END)

chain_input = workflow_input.compile()

if __name__ == "__main__":
    usr_input = input("\n请输入内容或 URL：")
    if usr_input.strip():
        import asyncio
        result = asyncio.run(chain_input.ainvoke({"input_message": usr_input}))
