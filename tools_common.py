import requests
import time
import functools

SHARED_SYSTEM_PROMPT = (
    "当用户询问汇率但没有指定货币对时，必须先追问具体货币，不得自行假设或补全。"
    "对于涉及多个城市或多个查询的复杂问题，先简要列出你打算查询的内容，再调用工具。"
)
FAILURE_KEYWORDS = ["超时", "出错", "没有数据", "失败", "无法解析"]
MAX_RETRIES = 2
MAX_TOOL_CALLS_BEFORE_GIVE_UP = 4
MAX_ROUNDS = 3
MAX_LOOP_ITERATIONS = 5
MAX_TOOL_CALLS = 5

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
    url = f"https://timeapi.io/api/v1/time/current/zone?timeZone={timezone}"
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(url, timeout=10)
            data = response.json()
            if "date_time" in data:
                return f"{timezone} 当前时间：{data['date_time']}（{data.get('day_of_week', '')}）"
            return f"没有 {timezone} 的时区数据"
        except requests.exceptions.Timeout:
            if attempt == MAX_RETRIES - 1:
                return "时间查询超时，请稍后重试"
            continue
        except Exception as e:
            if attempt == MAX_RETRIES - 1:
                return f"时间查询出错：{str(e)}"
            continue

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

def log_tool(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        print(f"[工具日志] {func.__name__} | 参数：{kwargs} | 耗时：{elapsed:.2f}s | 结果：{str(result)[:80]}")
        return result
    return wrapper