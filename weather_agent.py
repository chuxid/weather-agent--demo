from openai import OpenAI
import json
import os
import time
from tools_common import get_weather, get_current_time, get_exchange_rate, calculate, FAILURE_KEYWORDS, MAX_RETRIES, MAX_ROUNDS, MAX_LOOP_ITERATIONS, MAX_TOOL_CALLS

# ========== 1. 工具定义区 ==========
def register_tool(name, func, description, parameters):
    return {
        "name": name,
        "func": func,
        "schema": {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": parameters
            }
        }
    }



TOOLS = [
    register_tool(
        "get_weather",
        get_weather,
        "查询指定城市的天气",
        {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名称，比如 北京"}
            },
            "required": ["city"]
        }
    ),
    register_tool(
        "get_current_time",
        get_current_time,
        "查询指定时区的当前时间。参数必须是 IANA 时区名，例如 Asia/Shanghai、America/New_York",
        {
            "type": "object",
            "properties": {
                "timezone": {"type": "string", "description": "IANA 时区名，如 Asia/Shanghai"}
            },
            "required": ["timezone"]
        }
    ),
    register_tool(
        "get_exchange_rate",
        get_exchange_rate,
        "查询两种货币之间的汇率。参数必须使用 ISO 4217 三字母货币代码，例如 USD、CNY",
        {
            "type": "object",
            "properties": {
                "from_currency": {"type": "string", "description": "源货币代码，如 USD"},
                "to_currency": {"type": "string", "description": "目标货币代码，如 CNY"}
            },
            "required": ["from_currency", "to_currency"]
        }
    ),
    register_tool(
        "calculate",
        calculate,
        "计算数学表达式，比如 (23 + 45) * 2",
        {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "数学表达式，只能用数字和 + - * / ( ) . 和空格"}
            },
            "required": ["expression"]
        }
    ),
]

# ========== 2. 提示词配置区 ==========
SYSTEM_PROMPT = ("当用户询问汇率但没有指定货币对时，必须先追问具体货币，不得自行假设或补全。"
                 "对于涉及多个城市或多个查询的复杂问题，先简要列出你打算查询的内容，再调用工具。")

# ========== 3. 循环与运行区 ==========
def run_agent(user_input, messages):
    client = OpenAI(
        api_key=os.environ.get("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com/v1"
    )
    messages.append({"role": "user", "content": user_input})
    final_answer = None
    tool_call_count = 0 # 新增计数器
    retry_count = 0

    for i in range(MAX_LOOP_ITERATIONS):  # 最多循环 5 次，防止死循环
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            tools=[t["schema"] for t in TOOLS]
        )

        msg = response.choices[0].message

        print(f"第 {i + 1} 轮，tool_calls 是否为 None：{msg.tool_calls is None}")

        # 如果模型没有要调工具，说明它给出了最终回答
        if not msg.tool_calls:
            final_answer = msg.content
            break

        # 模型要调工具，把它的调用请求加进历史
        messages.append(msg)

        # 逐个执行它请求的工具
        for tool_call in msg.tool_calls:
            tool_call_count += 1
            if tool_call_count > MAX_TOOL_CALLS:
                print(f"工具调用次数超过上限，停止执行")
                return final_answer, messages
            tool = next((t for t in TOOLS if t["name"] == tool_call.function.name), None)
            if tool:
                args = json.loads(tool_call.function.arguments)
                start = time.time()
                result = tool["func"](**args)
                elapsed = time.time() - start
                print(f"[工具日志] {tool['name']} | 参数：{args} | 耗时：{elapsed:.2f}s | 结果：{str(result)[:80]}")
                is_failure = any(kw in result for kw in FAILURE_KEYWORDS)
                if is_failure:
                    retry_count += 1
                    if retry_count >= MAX_RETRIES:
                        final_answer = "抱歉，工具多次调用失败，我暂时无法完成这个查询，请稍后再试。"
                        return final_answer, messages
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })
    return final_answer, messages


if __name__ == "__main__":
    messages = []

    while True:
        user_input = input("你：")
        if user_input.lower() == "exit":
            break
        user_indices = [
            i for i, m in enumerate(messages)
            if (m["role"] if isinstance(m,dict) else m.role) == "user"
        ]
        if len(user_indices) > MAX_ROUNDS:
            messages = messages[user_indices[-MAX_ROUNDS]:]

        final_answer, messages = run_agent(user_input, messages)
        print("最终回答：", final_answer)



