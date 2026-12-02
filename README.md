# 天气查询 Agent（手写工具调用循环）

一个不依赖任何 Agent 框架的最小实现：模型决定是否调用工具，Python 代码执行工具，结果回传后模型生成最终回答。

## 项目做什么

用户提问天气时，模型会判断是否需要调用 `get_weather` 工具。如果需要，它会输出结构化的工具调用请求；Python 代码执行该函数并把结果回传给模型，模型再基于结果生成自然语言回答。整个过程用一个 `for` 循环驱动，最大 5 轮，防止死循环。

当前 `get_weather` 使用模拟数据（北京、上海、温州），真实 API 调用逻辑保留在代码注释和提交历史中。

## 怎么运行

1. 安装依赖：`pip install openai`
2. 将代码中的 `your_deepseek_api_key` 替换为真实的 DeepSeek API Key
3. 运行 `weather _agent.py`

## 技术点

- 手写工具调用循环，未使用 LangChain、LangGraph 等框架
- 用 JSON Schema 描述工具参数，模型输出结构化的 `tool_calls`
- 通过 `tool_call_id` 将工具结果与模型请求对应
- 设置最大轮数（`range(5)`）作为终止条件

## 踩过的坑

- **`NameError: name 'final_answer' is not defined`**：`final_answer = None` 的初始化位置不对或丢失，导致循环结束后打印时变量不存在。修复方式是把它放在循环之前、与 `messages` 平级。
- **最大轮数设为 1 时没有最终输出**：模型第一轮只请求调用工具，需要第二轮才能基于工具结果生成回答。这说明轮数上限至少要能容纳“决策—执行—再决策”的完整往复。
- **曾接入 OpenWeatherMap 真实 API**：国内网络访问不稳定，频繁超时，最终改回模拟数据以保证流程可稳定演示。真实 API 调用逻辑保留在提交历史中。
