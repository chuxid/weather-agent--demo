# 启动说明

## 环境要求

- Python 3.10 及以�?
- 可访�?wttr.in、timeapi.io、frankfurter.app 的网�?
- DeepSeek API Key（从 platform.deepseek.com 获取�?

## 安装依赖

pip install openai requests

LangGraph 版还需�?

pip install langgraph langchain-openai

## 设置环境变量

Windows PowerShell（永久，对当前用户生效）�?

[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "sk-你的key", "User")

设置后需要重启终端或 PyCharm。临时设置（只对当前窗口有效）：

$env:DEEPSEEK_API_KEY = "sk-你的key"

## 运行

手写版：

python "weather_agent.py"

LangGraph 版：

python langgraph_demo.py

两个脚本都支持多轮对话，输入问题后回车，输入 exit 退出�?

## 常见问题

- �?401 / Missing credentials：环境变量没设置或没重启终端
- �?402 Insufficient Balance：DeepSeek 账户余额不足，需要充�?
- 天气/时间/汇率查询超时：外部接口偶发波动，稍后重试
- LangGraph 版报 `GraphRecursionError`：检�?`limited_tools_condition` 是否被误�
