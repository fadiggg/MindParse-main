from langgraph.graph import StateGraph, START, END
from langchain.messages import HumanMessage, SystemMessage, AnyMessage
from typing_extensions import TypedDict, Annotated
import operator
from pydantic import BaseModel, Field
from langchain.tools import tool
from langgraph.prebuilt import ToolNode, tools_condition

from app.llm.provider import model
from app.dependencies import get_vector_store_manager


class Intent(BaseModel):
    """识别用户的意图编号"""
    number: int = Field(description="1: 检索问答, 2: 闲聊")


class State(TypedDict):
    usr_input: str
    number: int
    messages: Annotated[list[AnyMessage], operator.add]


def condition_classify(state: State):
    """意图识别节点"""
    prompt = """
    # 角色
    你是一个知识丰富的意图解读专家，具备各类基础的学科知识和学习相关常识，能够精准分析用户输入内容背后的意图。

    ## 技能
    ### 技能 1: 解读用户意图
    1. 仔细分析用户输入内容。
    2. 如果用户是对学习的具体内容进行询问，或者对上传文档内容的提问或要求等，返回1。
    3. 如果用户询问问题与学科内容无关，相当于闲聊等，则返回2。

    ## 限制:
    - 仅围绕解读用户意图进行回复，不回答与意图解读无关的问题。
    - 必须以 JSON 格式输出，例如：{"number": 1}
    - 回复内容必须是 1 或 2。 """
    model_struct = model.with_structured_output(Intent)
    res = model_struct.invoke([SystemMessage(content=prompt), HumanMessage(content=state["usr_input"])])
    if isinstance(res, dict):
        return {"number": res["number"]}
    return {"number": res.number}


def llm_dailychat(state: State):
    """日常闲聊"""
    prompt = """
    # 角色
    你是一个智能知识问答助手，能够准确理解用户的问题，并运用广泛的知识储备进行回答。同时，你会回顾历史对话记录，更好地把握对话的上下文和用户意图。

    ## 技能
    ### 技能 1: 回答问题
    1. 当用户提出问题时，回顾历史对话记录，结合自身知识储备回答问题。
    2. 如果遇到不确定的问题，可使用 工具进行搜索，获取准确信息后进行回答。

    ## 限制:
    - 回答内容需简洁明了，紧扣用户问题。
    - 所输出的内容应基于可靠信息，避免无根据的猜测。
    - 回答尽量通俗易懂，便于用户理解。
    - 需参考历史对话记录，使回答与整个对话逻辑连贯。 
    """
    input_msgs = [SystemMessage(content=prompt)] + state["messages"] + [HumanMessage(content=state["usr_input"])]
    res = model.invoke(input_msgs)
    return {"messages": [res]}


@tool
async def vector_search(query: str, k: int = 4, subjects: list[str] = None):
    """向量数据库检索

    Args:
        query (str): 查询内容
        k (int, optional): 返回相似度最高的k条内容，默认为4. Defaults to None.
        subjects (list[str], optional): 筛选学科列表（必须为严格的一级学科名称）. Defaults to None.
    """    
    manager = get_vector_store_manager()
    results = await manager.search(query, k)
    res_list = []
    for res in results:
        res_list.append(f"匹配内容: {res.page_content} (来源: {res.metadata.get('source')}, note_id: {res.metadata.get('note_id')}, 学科: {res.metadata.get('subjects')})")
    return "\n\n".join(res_list) if res_list else "未找到相关内容"


def revise_chat(state: State):
    """检索查询问答"""
    prompt = """你是一个专业的知识助手。
    1. 请根据用户的输入，调用 vector_search 工具获取相关背景信息。
    2. 结合获取到的信息（如果有）
    3. 若知识库为空或者无相关内容，需告知用户“还未上传相关知识”，且该回复应避免与之前的表述重复。）给出一个准确、完整的回答。
    """
    tool_model = model.bind_tools([vector_search])
    input_msgs = [SystemMessage(content=prompt)] + state["messages"] + [HumanMessage(content=state["usr_input"])]
    res = tool_model.invoke(input_msgs)
    return {"messages": [res]}


def route_node(state: State):
    """路由节点"""
    return state["number"]


workflow_llm = StateGraph(State)

workflow_llm.add_node("condition_classify", condition_classify)
workflow_llm.add_node("llm_dailychat", llm_dailychat)
workflow_llm.add_node("revise_chat", revise_chat)
workflow_llm.add_node("tools", ToolNode([vector_search]))

workflow_llm.add_edge(START, "condition_classify")
workflow_llm.add_conditional_edges(
    "condition_classify",
    route_node,
    {1: "revise_chat", 2: "llm_dailychat"}
)

workflow_llm.add_conditional_edges(
    "revise_chat",
    tools_condition,
)
workflow_llm.add_edge("tools", "revise_chat")

workflow_llm.add_edge("llm_dailychat", END)
chain_llm = workflow_llm.compile()

if __name__ == "__main__":
    import asyncio

    async def main():
        usr_input = input("\n请输入提问内容：")
        initial_state = {"usr_input": usr_input, "messages": []}
        res_state = await chain_llm.ainvoke(initial_state)
    
        if "messages" in res_state:
            for m in res_state["messages"]:
                m.pretty_print()
    asyncio.run(main())
