from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from typing import Annotated
from pydantic import Field
import os
import requests
import time
import functools
import json


# ========== 1. 工具定义区 ==========
# 1. 用 @tool 定义工具（对应你手写的 get_weather 函数 + tools 列表）

def log_tool(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        print(f"[工具日志] {func.__name__} | 参数：{kwargs} | 耗时：{elapsed:.2f}s | 结果：{str(result)[:80]}")
        return result
    return wrapper

@tool
@log_tool
def get_weather(city: str) -> str:
    """查询指定城市的天气"""
    url = f"https://wttr.in/{city}?format=j1"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        current = data["current_condition"][0]
        desc = current["lang_zh"][0]["value"] if "lang_zh" in current else current["weatherDesc"][0]["value"]
        return f"{city}：{desc}，温度 {current['temp_C']}°C，湿度 {current['humidity']}%"
    except requests.exceptions.Timeout:
        return "天气查询超时，请稍后重试"
    except Exception as e:
        return f"天气查询出错：{str(e)}"

@tool
@log_tool
def get_current_time(timezone: str) -> str:
    """查询指定时区的当前时间。参数必须是 IANA 时区名，例如 Asia/Shanghai、America/New_York"""
    url = f"https://timeapi.io/api/v1/time/current/zone?timeZone={timezone}"
    for attempt in range(2):
        try:
            response = requests.get(url, timeout=10)
            data = response.json()
            if "date_time" in data:
                return f"{timezone} 当前时间：{data['date_time']}（{data.get('day_of_week', '')}）"
            return f"没有 {timezone} 的时区数据"
        except requests.exceptions.Timeout:
            if attempt == 0:
                continue
            return "时间查询超时，请稍后重试"
        except Exception as e:
            if attempt == 0:
                continue
            return f"时间查询出错：{str(e)}"

@tool
@log_tool
def get_exchange_rate(
    from_currency: Annotated[str, Field(description="源货币的 ISO 4217 三字母代码，如 USD、EUR、JPY")],
    to_currency: Annotated[str, Field(description="目标货币的 ISO 4217 三字母代码，如 CNY")]
) -> str:
    """查询两种货币之间的汇率。参数必须使用 ISO 4217 三字母货币代码，例如 USD、CNY、EUR、JPY，不要使用中文货币名称。如果工具返回没有数据，必须如实告知用户，不得自行推算。"""
    url = f"https://api.frankfurter.app/latest?from={from_currency}&to={to_currency}"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if "rates" in data and to_currency in data["rates"]:
            rate = data["rates"][to_currency]
            return f"1 {from_currency} = {rate} {to_currency}（数据日期：{data.get('date', '未知')}）"
        return f"没有 {from_currency} 到 {to_currency} 的汇率数据"
    except requests.exceptions.Timeout:
        return "汇率查询超时，请稍后重试"
    except Exception as e:
        return f"汇率查询出错：{str(e)}"

TOOL_REGISTRY = [
    {"name": "get_weather", "func": get_weather, "description": "查询指定城市的天气"},
    {"name": "get_current_time", "func": get_current_time, "description": "查询指定时区的当前时间"},
    {"name": "get_exchange_rate", "func": get_exchange_rate, "description": "查询两种货币之间的汇率"},
]

tools = [t["func"] for t in TOOL_REGISTRY]

# 2. 初始化模型并绑定工具
planner_llm = ChatOpenAI(
    model="deepseek-chat",
    api_key=os.environ.get("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com/v1"
)
llm = ChatOpenAI(
    model="deepseek-chat",
    api_key=os.environ.get("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com/v1"
).bind_tools(tools)

# ========== 2. 提示词与节点配置区 ==========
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
        "银行牌价等工具不支持的内容。"
        "你的输出只会被程序当作纯文本读取，不要输出任何尖括号或XML样式的标记"
        }
    response = planner_llm.invoke([plan_prompt] + state["messages"])
    content = response.content
    if "<｜｜DSML｜｜" in content:
        content = content.split("<｜｜DSML｜｜")[0].strip()
        if not content:
            content = ("查询计划：根据用户问题，调用对应的工具获取信息。"
                       "用户问天气就调用天气工具，问时间就调用时间工具，"
                       "问汇率就调用汇率工具。")
        response.content = content
    print("planner输出：", response.content)
    return {"messages": [response]}

UNSUPPORTED_KEYWORDS = ["历史走势", "中间价", "离岸汇率", "银行牌价", "走势图", "汇率影响因素"]

def plan_validator(state: MessagesState):
    last = state["messages"][-1].content
    check_prompt = {"role": "system", "content":
        "你是计划校验器。判断下面的查询计划是否只包含以下三个工具能完成的内容："
        "查询天气、查询当前时间、查询两种货币之间的汇率。"
        "如果计划中包含这三个工具做不到的内容（如历史走势、中间价、离岸汇率、银行牌价、汇率影响因素等），"
        "返回 JSON：{\"feasible\": false, \"unsupported_steps\": [\"...\"]}；"
        "否则返回 {\"feasible\": true, \"unsupported_steps\": []}。只返回 JSON，不要其他文字。"}
    check_response = planner_llm.invoke([check_prompt, {"role": "user", "content": last}])
    try:
        result = json.loads(check_response.content)
        if not result.get("feasible", True):
            note = {"role": "system", "content": f"计划中包含工具不支持的内容（{', '.join(result.get('unsupported_steps', []))}），请忽略这些步骤，只执行可用工具能完成的查询。"}
            return {"messages": [note]}
    except json.JSONDecodeError:
        pass
    found = [kw for kw in UNSUPPORTED_KEYWORDS if kw in last]
    print(f"plan_validator 检测到：{found}")
    if found:
        note = {"role": "system", "content": f"计划中包含工具不支持的内容（{', '.join(found)}），请忽略这些步骤，只执行可用工具能完成的查询。"}
        return {"messages": [note]}
    return {"messages": []}

def agent_node(state: MessagesState):
    system_msg = {"role": "system",
                  "content": "当用户询问汇率但没有指定货币对时，"
                             "必须先追问具体货币，不得自行假设或补全。"
                             "请按照上一条消息中的计划执行查询。"
                             "禁止在回答中输出任何工具调用语法或 XML 标记，"
                             "只通过 tool_calls 字段调用工具"}
    response = llm.invoke([system_msg] + state["messages"])
    content = response.content
    if content and "<｜｜DSML｜｜" in content:
        content = content.split("<｜｜DSML｜｜")[0].strip()
        if not content:
            content = "抱歉，我暂时无法完成这个查询，请换个方式再问一次。"
        response.content = content
    return {"messages": [response]}

def limited_tools_condition(state: MessagesState):
    messages = state["messages"]
    last_user_idx = -1
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].type == "human":
            last_user_idx = i
            break
    tool_count = sum(1 for m in messages[last_user_idx + 1:] if m.type == "tool")
    if tool_count >= 5:
        print(f"触发上限，返回 END")
        return END
    print(f"未触发上限，返回 tools_condition")
    return tools_condition(state)

FAILURE_KEYWORDS = ["超时", "出错", "没有数据", "失败", "无法解析"]

def retry_condition(state: MessagesState):
    messages = state["messages"]
    last_tool = None
    for m in reversed(messages):
        if m.type == "tool":
            last_tool = m
            break
    if last_tool is None:
        return "agent"
    content = str(last_tool.content)
    is_failure = any(kw in content for kw in FAILURE_KEYWORDS)
    if not is_failure:
        return "agent"
    last_user_idx = -1
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].type == "human":
            last_user_idx = i
            break
    tool_count = sum(1 for m in messages[last_user_idx + 1:] if m.type == "tool")
    if tool_count >= 4:
        print(f"重试耗尽，返回 give_up")
        return "give_up"
    print(f"检测到工具失败，返回 retry")
    return "retry"

def give_up_node(state: MessagesState):
    return {"messages": [{"role": "assistant", "content": "抱歉，工具多次调用失败，我暂时无法完成这个查询，请稍后再试。"}]}
# ========== 3. 图构建与运行区 ==========
# 4. 构建图（对应你手写的 for 循环结构）
graph = StateGraph(MessagesState)
graph.add_node("agent", agent_node)
graph.add_node("tools", ToolNode(tools))  # 一行替代你的工具执行循环
graph.add_node("planner", planner_node)
graph.add_node("plan_validator", plan_validator)

graph.add_edge(START, "planner")
graph.add_edge("planner", "plan_validator")
graph.add_edge("plan_validator", "agent")
graph.add_node("give_up", give_up_node)

# 条件边：有 tool_calls 就去 tools，没有就去 END（对应你的 if not msg.tool_calls: break）
graph.add_conditional_edges(
    "agent",
    limited_tools_condition,
    {"tools": "tools", "__end__": END}
)

# 工具执行完回到 agent（对应你循环的下一轮迭代）
graph.add_conditional_edges(
    "tools",
    retry_condition,
    {"agent": "agent", "retry": "agent", "give_up": "give_up"}
)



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