import requests
import time
import functools

SHARED_SYSTEM_PROMPT = (
    "当用户询问汇率但没有指定货币对时，必须先追问具体货币，不得自行假设或补全。"
    "对于涉及多个城市或多个查询的复杂问题，先简要列出你打算查询的内容，再调用工具。"
)
PLANNER_PROMPT = (
    "你是一个规划器。只输出自然语言的查询步骤，"
    "列出需要查询哪些信息、按什么顺序。"
    "禁止输出任何工具调用语法、XML 标记、函数调用格式。"
    "禁止在计划中要求用户确认或补充信息，不要追问，"
    "不要给出最终答案，不要编造数据。如果用户的问题已经明确了查询对象，"
    "直接列出对应的查询步骤即可。"
    "注意：当前只有四个工具可用——查询天气（get_weather）、查询当前时间（get_current_time）、查询两种货币之间的汇率（get_exchange_rate）、计算数学表达式（calculate）。"
    "只列出这四个工具能完成的步骤，不要规划历史走势、中间价、离岸汇率、银行牌价等工具不支持的内容。"
    "你的输出只会被程序当作纯文本读取，不要输出任何尖括号或XML样式的标记"
)

PLAN_VALIDATOR_PROMPT = (
    "你是计划校验器。判断下面的查询计划是否只包含以下四个工具能完成的内容："
    "查询天气（get_weather）、查询当前时间（get_current_time）、查询两种货币之间的汇率（get_exchange_rate）、计算数学表达式（calculate）。"
    "请把计划拆成步骤，每一步标注它对应的工具名；如果某一步没有对应工具，tool 设为 null。"
    "返回 JSON：{\"feasible\": true/false, \"unsupported_steps\": [\"...\"], \"plan_steps\": [{\"step\": \"...\", \"tool\": \"get_weather\"}]}。"
    "如果计划中包含这四个工具做不到的内容（如历史走势、中间价、离岸汇率、银行牌价、汇率影响因素等），"
    "把对应步骤放进 unsupported_steps，feasible 设为 false。只返回 JSON，不要其他文字。"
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

def calculate(expression):
    try:
        allowed = set("0123456789+-*/(). ")
        if not set(expression) <= allowed:
            return "计算表达式只能包含数字和 + - * / ( ) . 和空格"
        result = eval(expression, {"__builtins__": {}}, {})
        return f"{expression} = {result}"
    except Exception as e:
        return f"计算出错：{str(e)}"

def log_tool(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        print(f"[工具日志] {func.__name__} | 参数：{kwargs} | 耗时：{elapsed:.2f}s | 结果：{str(result)[:80]}")
        return result
    return wrapper