# 天气查询 Agent（手写工具调用循环）

[![Run Tests](https://github.com/chuxid/weather-agent--demo/actions/workflows/test.yml/badge.svg)](https://github.com/chuxid/weather-agent--demo/actions/workflows/test.yml)

这个项目记录了我从零手写 Agent 工具调用循环，到用 LangGraph 对照实现，再到扩展为多工具、多轮对话、带规划节点、计划校验和重试机制的 Agent 的完整过程。每个技术点后面都有对应的真实调试记录。

## 项目做什么

用户提问时，模型会判断是否需要调用工具。目前支持三个工具：`get_weather` 查询天气，`get_current_time` 查询当前时间，`get_exchange_rate` 查询两种货币之间的汇率。模型可以在一轮里同时请求多个工具，代码执行后将结果回传，模型再基于结果生成自然语言回答。手写版和 LangGraph 版均支持多轮对话，并对过长的历史按轮裁剪以缓解上下文干扰。通过 system 提示约束模型在信息不完整时必须追问、不得自行推算。LangGraph 版增加了 `planner` 节点、`plan_validator` 节点和 `retry_condition` 条件边；手写版也增加了 `FAILURE_KEYWORDS` 失败检测和 `retry_count` 重试兜底。

两个版本的三个工具均已接入真实数据源：天气（wttr.in）、时区（timeapi.io）、汇率（frankfurter）。API Key 通过环境变量 `DEEPSEEK_API_KEY` 读取，不硬编码在代码中。工具函数和可配置常量抽到了共享模块 `tools_common.py`，两个版本都从这里导入。

## 项目结构

| 文件 | 职责 |
|------|------|
| `weather_agent.py` | 手写版 Agent：工具注册表、`run_agent` 循环、多轮对话与历史裁剪、失败检测与重试兜底 |
| `langgraph_demo.py` | LangGraph 对照版：`planner` → `plan_validator` → `agent` → `tools` 图结构，`checkpointer` 管理状态，`retry_condition` 和 `give_up` 节点 |
| `tools_common.py` | 共享工具模块：三个纯函数（天气、时间、汇率）、`log_tool` 装饰器、`FAILURE_KEYWORDS`、可配置阈值常量 |
| `test_tools.py` | 单元测试：8 个测试，用 `unittest.mock` 替换 `requests.get`，覆盖正常、异常、超时分支，不依赖外部 API |
| `test_agent.py` | 集成测试：mock 模型客户端和天气数据，验证 `run_agent` 完整链路，完全离线可跑 |
| `run.py` | 统一命令行入口：`python run.py handwritten` 或 `python run.py langgraph`，自动选择 venv 的 Python |
| `SETUP.md` | 启动说明：依赖安装、环境变量设置、运行命令、常见问题对照 |
| `.github/workflows/test.yml` | GitHub Actions 工作流：push 到 main 或 PR 时自动运行 `test_tools.py` 和 `test_agent.py` |
| `LICENSE` | MIT 许可证 |

## 怎么运行

详细步骤见 [SETUP.md](SETUP.md)，包括依赖安装、环境变量设置、两个脚本的运行命令和常见问题对照。简要版：

1. 安装依赖：`pip install openai requests`（LangGraph 版还需 `pip install langgraph langchain-openai`）
2. 设置环境变量：`[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "sk-你的key", "User")`，然后重启终端
3. 统一入口：`python run.py handwritten` 运行手写版，`python run.py langgraph` 运行 LangGraph 版
4. 运行单元测试：`python test_tools.py`
5. 运行集成测试：`python test_agent.py`

也可以直接运行 `weather_agent.py` 或 `langgraph_demo.py`，输入问题后回车；输入 `exit` 退出。

## 使用示例

### 手写版：天气查询

```text
你：北京天气怎么样
第 1 轮，tool_calls 是否为 None：False
[工具日志] get_weather | 参数：{'city': '北京'} | 耗时：0.85s | 结果：北京：Smoky haze，温度 -2°C，湿度 40%
第 2 轮，tool_calls 是否为 None：True
最终回答：北京当前天气：烟霾（Smoky haze），气温 -2°C，湿度 40%。天气较冷且有霾，外出建议注意保暖并做好防护。
