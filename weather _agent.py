from openai import OpenAI
import json
import requests

client = OpenAI(
    api_key="your_deepseek_api_key",
    base_url="https://api.deepseek.com/v1"
)

messages = [
    {"role": "user", "content": "温州和北京天气分别怎么样"}
]

final_answer = None

def get_weather(city):
    weather_data = {
        "北京": "晴，25°C",
        "上海": "多云，22°C",
        "温州": "小雨，20°C"
    }
    return weather_data.get(city, "没有这个城市的数据")

def get_weather(city):
    weather_data = {
        "北京": "晴，25°C",
        "上海": "多云，22°C",
        "温州": "小雨，20°C"
    }
    return weather_data.get(city, "没有这个城市的数据")

    try:
        response = requests.get(url, params=params, timeout=10)
        data = response.json()

        if data.get("cod") != 200:
            return f"查询失败：{data.get('message', '未知错误')}"

        weather_desc = data["weather"][0]["description"]
        temp = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        humidity = data["main"]["humidity"]

        return f"{city}：{weather_desc}，温度 {temp}°C（体感 {feels_like}°C），湿度 {humidity}%"
    except requests.exceptions.Timeout:
        return "天气查询超时，请稍后重试"
    except Exception as e:
        return f"天气查询出错：{str(e)}"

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
    }
]

for i in range(5):  # 最多循环 5 次，防止死循环
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=messages,
        tools=tools
    )

    msg = response.choices[0].message

    print(f"第 {i + 1} 轮，tool_calls 是否为 None：{msg.tool_calls is None}")

    # 如果模型没有要调工具，说明它给出了最终回答
    if not msg.tool_calls:
        print("最终回答：", msg.content)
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

print("最终回答：", final_answer)