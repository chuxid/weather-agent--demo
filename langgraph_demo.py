from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from typing import Annotated
from pydantic import Field

# 1. 用 @tool 定义工具（对应你手写的 get_weather 函数 + tools 列表）
@tool
def get_weather(city: str) -> str:
    """查询指定城市的天气"""
    weather_data = {"北京": "晴，25°C", "上海": "多云，22°C", "温州": "小雨，20°C"}
    return weather_data.get(city, "没有这个城市的数据")

@tool
def get_current_time(city: str) -> str:
    """查询指定城市的当前时间"""
    from datetime import datetime
    return f"{city}的当前时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

@tool
def get_exchange_rate(
        from_currency: Annotated[str, Field(description="源货币的 ISO 4217 三字母代码，如 USD、EUR、JPY")],
    to_currency: Annotated[str, Field(description="目标货币的 ISO 4217 三字母代码，如 CNY")]
) -> str:
    """查询两种货币之间的汇率。参数必须使用 ISO 4217 三字母货币代码，
    例如 USD、CNY、EUR、JPY，不要使用中文货币名称。如果工具返回没有数据，必须如实告知用户，不得自行推算。"""
    rates = {
        ("USD", "CNY"): 7.25,
        ("EUR", "CNY"): 7.85,
        ("JPY", "CNY"): 0.048,
    }
    rate = rates.get((from_currency, to_currency))
    print(f"汇率工具参数：{from_currency} -> {to_currency}")
    if rate:
        return f"1 {from_currency} = {rate} {to_currency}"
    return f"没有 {from_currency} 到 {to_currency} 的汇率数据"

tools = [get_weather, get_current_time, get_exchange_rate]

# 2. 初始化模型并绑定工具
planner_llm = ChatOpenAI(
    model="deepseek-chat",
    api_key="your_deepseek_api_key",
    base_url="https://api.deepseek.com/v1"
)
llm = ChatOpenAI(
    model="deepseek-chat",
    api_key="your_deepseek_api_key",
    base_url="https://api.deepseek.com/v1"
).bind_tools(tools)

# 3. Agent 节点：调用模型（对应你循环里的 client.chat.completions.create）
def planner_node(state: MessagesState):
    plan_prompt = {"role": "system", "content":
        "你是一个规划器。只输出自然语言的查询步骤，"
        "列出需要查询哪些信息、按什么顺序。"
        "禁止输出任何工具调用语法、XML 标记、函数调用格式。"
        "禁止在计划中要求用户确认或补充信息，不要追问，"
        "不要给出最终答案，不要编造数据。如果用户的问题已经明确了查询对象，"
        "直接列出对应的查询步骤即可。"
        "注意：当前只有三个工具可用——查询天气、查询当前时间、查询两种货币之间的汇率。"
        "只列出这三个工具能完成的步骤，不要规划历史走势、中间价、离岸汇率、"
        "银行牌价等工具不支持的内容。"}
    response = planner_llm.invoke([plan_prompt] + state["messages"])
    print("planner输出：", response.content)
    return {"messages": [response]}

def agent_node(state: MessagesState):
    system_msg = {"role": "system",
                  "content": "当用户询问汇率但没有指定货币对时，"
                             "必须先追问具体货币，不得自行假设或补全。"
                             "请按照上一条消息中的计划执行查询。"}
    response = llm.invoke([system_msg] + state["messages"])
    return {"messages": [response]}

# 4. 构建图（对应你手写的 for 循环结构）
graph = StateGraph(MessagesState)
graph.add_node("agent", agent_node)
graph.add_node("tools", ToolNode(tools))  # 一行替代你的工具执行循环
graph.add_node("planner", planner_node)
graph.add_edge(START, "planner")
graph.add_edge("planner", "agent")

def limited_tools_condition(state: MessagesState):
    tool_count = sum(1 for m in state["messages"] if m.type == "tool")
    if tool_count >= 5:
        print(f"触发上限，返回 END")
        return END
    print(f"未触发上限，返回 tools_condition")
    return tools_condition(state)

# 条件边：有 tool_calls 就去 tools，没有就去 END（对应你的 if not msg.tool_calls: break）
graph.add_conditional_edges(
    "agent",
    limited_tools_condition,
    {"tools": "tools", "__end__": END}
)

# 工具执行完回到 agent（对应你循环的下一轮迭代）
graph.add_edge("tools", "agent")

memory = MemorySaver()
app = graph.compile(checkpointer=memory)

# 5. 运行
config = {"configurable": {"thread_id": "user-plan-1"}}

while True:
    user_input = input("你：")
    if user_input.lower() == "exit":
        break
    result = app.invoke(
        {"messages": [{"role": "user", "content": user_input}]},
        config=config
    )
    print("最终回答：", result["messages"][-1].content)