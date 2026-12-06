from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool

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

tools = [get_weather, get_current_time]

# 2. 初始化模型并绑定工具
llm = ChatOpenAI(
    model="deepseek-chat",
    api_key="your_deepseek_api_key",
    base_url="https://api.deepseek.com/v1"
).bind_tools(tools)

# 3. Agent 节点：调用模型（对应你循环里的 client.chat.completions.create）
def agent_node(state: MessagesState):
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

# 4. 构建图（对应你手写的 for 循环结构）
graph = StateGraph(MessagesState)
graph.add_node("agent", agent_node)
graph.add_node("tools", ToolNode(tools))  # 一行替代你的工具执行循环
graph.add_edge(START, "agent")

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

app = graph.compile()

# 5. 运行
result = app.invoke({
    "messages": [{"role": "user", "content": "北京现在几点？天气怎么样？"}]
})
print(result["messages"][-1].content)