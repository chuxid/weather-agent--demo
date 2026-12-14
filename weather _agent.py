from openai import OpenAI
import json
import requests

client = OpenAI(
    api_key="your_deepseek_api_key",
    base_url="https://api.deepseek.com/v1"
)

SYSTEM_PROMPT = ("当用户询问汇率但没有指定货币对时，必须先追问具体货币，不得自行假设或补全。"
                 "对于涉及多个城市或多个查询的复杂问题，先简要列出你打算查询的内容，再调用工具。")

def get_weather(city):
    url = f"https://wttr.in/{city}?format=j1"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        current = data["current_condition"][0]
        desc = current["lang_zh"][0]["value"] if "lang_zh" in current else current["weatherDesc"][0]["value"]
        temp = current["temp_C"]
        humidity = current["humidity"]
        return f"{city}：{desc}，温度 {temp}°C，湿度 {humidity}%"
    except requests.exceptions.Timeout:
        return "天气查询超时，请稍后重试"
    except Exception as e:
        return f"天气查询出错：{str(e)}"

def get_current_time(timezone):
    url = f"https://timeapi.io/api/v1/Time/current/zone?timeZone={timezone}"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if "date_time" in data:
            return f"{timezone} 当前时间：{data['date_time']}（{data.get('dayOfWeek', '')}）"
        return f"没有 {timezone} 的时区数据"
    except requests.exceptions.Timeout:
        return "时间查询超时，请稍后重试"
    except Exception as e:
        return f"时间查询出错：{str(e)}"

def get_exchange_rate(from_currency, to_currency):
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

tools = [
  {
      "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的天气",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，比如 北京"
                    }
                },
                "required": ["city"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "查询指定时区的当前时间。参数必须是 IANA 时区名，例如 Asia/Shanghai、America/New_York、Europe/London",
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "IANA 时区名，如 Asia/Shanghai、America/New_York"
                    }
                },
                "required": ["timezone"]
            }
        }
    },
{
        "type": "function",
        "function": {
            "name": "get_exchange_rate",
            "description": "查询两种货币之间的汇率，比如美元兑人民币",
            "parameters": {
                "type": "object",
                "properties": {
                    "from_currency": {
                        "type": "string",
                        "description": "源货币代码，比如 USD"
                    },
                    "to_currency": {
                        "type": "string",
                        "description": "目标货币代码，比如 CNY"
                    }
                },
                "required": ["from_currency", "to_currency"]
            }
        }
    }
]

def run_agent(user_input, messages):
    messages.append({"role": "user", "content": user_input})
    final_answer = None

    for i in range(5):  # 最多循环 5 次，防止死循环
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            tools=tools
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
            if tool_call.function.name == "get_weather":
                # 从模型给的参数里取出城市名
                args = json.loads(tool_call.function.arguments)
                result = get_weather(args["city"])
                # 把工具结果作为一条 tool 消息加进历史
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })
            elif tool_call.function.name == "get_current_time":
                args = json.loads(tool_call.function.arguments)
                result = get_current_time(args["timezone"])
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })
            elif tool_call.function.name == "get_exchange_rate":
                args = json.loads(tool_call.function.arguments)
                result = get_exchange_rate(args["from_currency"], args["to_currency"])
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })
    return final_answer, messages

messages = []

while True:
    user_input = input("你：")
    if user_input.lower() == "exit":
        break

    MAX_ROUNDS = 3  # 保留最近 3 轮

    user_indices = [
        i for i, m in enumerate(messages)
        if (m["role"] if isinstance(m,dict) else m.role) == "user"
    ]
    if len(user_indices) > MAX_ROUNDS:
        messages = messages[user_indices[-MAX_ROUNDS]:]

    final_answer, messages = run_agent(user_input, messages)
    print("最终回答：", final_answer)



