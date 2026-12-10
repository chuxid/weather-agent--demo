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

@tool
def get_exchange_rate(from_currency:str, to_currency:str) -> str:
    """查询两种货币之间的汇率，比如美元兑人民币"""
    rates = {
        ("USD", "CNY"): 7.25,
        ("EUR", "CNY"): 7.85,
        ("JPY", "CNY"): 0.048,
    }
    rate = rates.get((from_currency, to_currency))
    if rate:
        return f"1 {from_currency} = {rate} {to_currency}"
    return f"没有 {from_currency} 到 {to_currency} 的汇率数据"

tools = [get_weather, get_current_time, get_exchange_rate]

# 2. 初始化模型并绑定工具
llm = ChatOpenAI(
    model="deepseek-chat",
    api_key="your_deepseek_api_key",
    base_url="https://api.deepseek.com/v1"
).bind_tools(tools)

# 3. Agent 节点：调用模型（对应你循环里的 client.chat.completions.create）
def agent_node(state: MessagesState):
    system_msg = {"role": "system",
                  "content": "当用户询问汇率但没有指定货币对时，必须先追问具体货币，不得自行假设或补全。"}
    response = llm.invoke(state["messages"] + state["messages"])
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
messages = []

while True:
    user_input = input("你：")
    if user_input.lower() == "exit":
        break

    messages.append({"role": "user", "content": user_input})
    MAX_ROUNDS = 3
    user_indices = [
        i for i, m in enumerate(messages)
        if (m["role"] if isinstance(m, dict) else getattr(m, "type", None)) in ("user", "human")
    ]
    if len(user_indices) > MAX_ROUNDS:
        messages = messages[user_indices[-MAX_ROUNDS]:]

    result = app.invoke({"messages": messages})
    messages = result["messages"]

    print("最终回答：", messages[-1].content)