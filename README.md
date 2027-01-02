# 天气查询 Agent（手写工具调用循环）

[![Run Tests](https://github.com/chuxid/weather-agent--demo/actions/workflows/test.yml/badge.svg)](https://github.com/chuxid/weather-agent--demo/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/chuxid/weather-agent--demo)](https://github.com/chuxid/weather-agent--demo/releases)

这个项目记录了我从零手写 Agent 工具调用循环，到用 LangGraph 对照实现，再到扩展为多工具、多轮对话、带规划节点、计划校验和重试机制的 Agent 的完整过程。每个技术点后面都有对应的真实调试记录。

## 项目做什么

用户提问时，模型会判断是否需要调用工具。目前支持四个工具：`get_weather` 查询天气，`get_current_time` 查询当前时间，`get_exchange_rate` 查询两种货币之间的汇率，`calculate` 计算数学表达式。模型可以在一轮里同时请求多个工具，代码执行后将结果回传，模型再基于结果生成自然语言回答。手写版和 LangGraph 版均支持多轮对话，并对过长的历史按轮裁剪以缓解上下文干扰。通过 system 提示约束模型在信息不完整时必须追问、不得自行推算。LangGraph 版增加了 `planner` 节点、`plan_validator` 节点和 `retry_condition` 条件边；手写版也增加了 `FAILURE_KEYWORDS` 失败检测和 `retry_count` 重试兜底。

两个版本的三个外部数据源工具均已接入真实 API：天气（wttr.in）、时区（timeapi.io）、汇率（frankfurter）；另有一个本地的 `calculate` 计算器工具。API Key 通过环境变量 `DEEPSEEK_API_KEY` 读取，不硬编码在代码中。工具函数、可配置常量和公共 system 提示抽到了共享模块 `tools_common.py`，两个版本都从这里导入。

## 项目结构

| 文件 | 职责 |
|------|------|
| `weather_agent.py` | 手写版 Agent：工具注册表、`run_agent` 循环、多轮对话与历史裁剪、失败检测与重试兜底 |
| `langgraph_demo.py` | LangGraph 对照版：`planner` → `plan_validator` → `agent` → `tools` 图结构，`checkpointer` 管理状态，`retry_condition` 和 `give_up` 节点 |
| `tools_common.py` | 共享工具模块：四个纯函数（天气、时间、汇率、计算器）、`log_tool` 装饰器、`FAILURE_KEYWORDS`、`SHARED_SYSTEM_PROMPT`、`PLANNER_PROMPT`、`PLAN_VALIDATOR_PROMPT`、可配置阈值常量 |
| `test_tools.py` | 单元测试：12 个测试，用 `unittest.mock` 替换 `requests.get`，覆盖正常、异常、超时分支，以及 `calculate` 的正常和非法输入，不依赖外部 API |
| `test_agent.py` | 集成测试：mock 模型客户端和天气数据，验证 `run_agent` 完整链路，完全离线可跑 |
| `test_agent_langgraph.py` | LangGraph 版集成测试：mock 模型客户端和天气数据，验证完整图链路，完全离线可跑 |
| `run.py` | 统一命令行入口：`python run.py handwritten` 或 `python run.py langgraph`，自动选择 venv 的 Python |
| `SETUP.md` | 启动说明：依赖安装、环境变量设置、运行命令、常见问题对照 |
| `CHANGELOG.md` | 变更记录：`[Unreleased]` 和 `[1.0.0]` 的改动说明 |
| `requirements.txt` | 依赖清单：`openai`、`requests`、`langgraph`、`langchain-openai` |
| `.gitignore` | 忽略 `__pycache__`、`.venv`、`.idea`、`.env` 等 |
| `.github/workflows/test.yml` | GitHub Actions 工作流：push 到 main 或 PR 时自动运行三个测试文件 |
| `LICENSE` | MIT 许可证 |

## 怎么运行

详细步骤见 [SETUP.md](SETUP.md)，包括依赖安装、环境变量设置、两个脚本的运行命令和常见问题对照。简要版：

1. 安装依赖：`pip install -r requirements.txt`
2. 设置环境变量：`[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "sk-你的key", "User")`，然后重启终端
3. 统一入口：`python run.py handwritten` 运行手写版，`python run.py langgraph` 运行 LangGraph 版
4. 运行单元测试：`python test_tools.py`
5. 运行集成测试：`python test_agent.py`
6. 运行 LangGraph 版集成测试：`python test_agent_langgraph.py`（需要 venv 里有 `langgraph` 和 `langchain-openai`）

也可以直接运行 `weather_agent.py` 或 `langgraph_demo.py`，输入问题后回车；输入 `exit` 退出。

## 使用示例

### 手写版：天气查询

你：北京天气怎么样
第 1 轮，tool_calls 是否为 None：False
[工具日志] get_weather | 参数：{'city': '北京'} | 耗时：0.85s | 结果：北京：Smoky haze，温度 -2°C，湿度 40%
第 2 轮，tool_calls 是否为 None：True
最终回答：北京当前天气：烟霾（Smoky haze），气温 -2°C，湿度 40%。天气较冷且有霾，外出建议注意保暖并做好防护。

### 手写版：多轮对话

你：北京天气怎么样
最终回答：北京当前天气：烟霾，-2°C，湿度 40%。
你：上海呢
最终回答：上海当前天气：小雨，8°C，湿度 93%。

### LangGraph 版：先规划再执行

你：北京天气怎么样
planner输出：查询北京当前天气情况。
plan_validator 检测到：[]
未触发上限，返回 tools_condition
[工具日志] get_weather | 参数：{'city': '北京'} | 耗时：0.98s | 结果：北京：Smoky haze，温度 -2°C，湿度 40%
未触发上限，返回 tools_condition
最终回答：北京当前天气：有烟霾（Smoky haze），气温 -2°C，湿度 40%。

### 汇率查询

你：美元兑人民币汇率
最终回答：当前美元兑人民币汇率为：1 USD = 6.7118 CNY（数据日期：2026-12-16）。

### 工具失败时的诚实回答

你：北京天气怎么样
[工具日志] get_weather | 参数：{'city': '北京'} | 耗时：0.06s | 结果：天气查询出错：HTTPSConnectionPool(host='llll.in', port=443)...
最终回答：抱歉，天气查询工具出错了，没能获取到北京天气数据。错误原因是天气服务域名解析失败，这属于服务端问题，不会自行估算或编造数据。

### 计算器工具

你：帮我算一下 (23 + 45) * 2
第 1 轮，tool_calls 是否为 None：False
[工具日志] calculate | 参数：{'expression': '(23 + 45) * 2'} | 耗时：0.00s | 结果：(23 + 45) * 2 = 136
第 2 轮，tool_calls 是否为 None：True
最终回答：(23 + 45) × 2 = **136**

## 技术点

- 手写工具调用循环，未使用 LangChain、LangGraph 等框架
- 用 JSON Schema 描述工具参数，模型输出结构化的 `tool_calls`
- 通过 `tool_call_id` 将工具结果与模型请求对应
- 支持多工具调用：模型可在同一轮请求多个工具，代码遍历 `msg.tool_calls` 逐个执行
- 设置最大轮数（`MAX_LOOP_ITERATIONS = 5`）作为终止条件
- 手写版 `run_agent` 增加工具调用次数上限（`MAX_TOOL_CALLS = 5`），与 LangGraph 版的 `limited_tools_condition` 按当前轮统计工具调用次数的逻辑对齐
- 手写版 `run_agent` 增加 `FAILURE_KEYWORDS` 失败检测和 `retry_count` 计数器：工具返回含失败特征词时计数，累计到 `MAX_RETRIES`（默认 2）次返回固定兜底回答
- 支持四个工具（天气、时间、汇率、计算器），模型可根据问题在同一轮请求多个不同工具
- 汇率工具带方向性参数，模型能正确理解“人民币兑欧元”应填为 `CNY → EUR`
- 支持多轮对话：`messages` 在 `while` 循环外初始化，跨轮保留完整历史（含工具调用请求和结果），模型能基于上下文理解指代
- 历史裁剪按轮进行：找出所有用户消息的位置，保留最近 `MAX_ROUNDS`（默认 3）轮完整对话，保证工具请求与结果不被拆散
- 通过临时拼接 system 消息（`[system] + messages`）约束模型行为，不修改持久历史；system 提示要求未指定货币对时必须追问，禁止自行补全或推算
- 汇率工具描述明确要求使用 ISO 4217 三字母代码，实测“美元兑人民币”时模型正确填写 `USD/CNY`
- `planner` 提示词明确禁止输出工具调用语法和 XML 标记，实测计划输出为纯自然语言
- `planner` 提示词明确禁止追问和确认动作，实测“美元兑人民币汇率”时 agent 直接调用汇率工具，不再追问口径
- `planner` 提示词明确列出四个工具的能力范围，约束只规划现有工具能完成的步骤
- `planner_node` 增加输出过滤：检测到 `<｜｜DSML｜｜` 标记时截断到标记之前；过滤后为空时使用兜底计划
- 在 `planner` 和 `agent` 之间加入 `plan_validator` 节点，从纯关键词检测扩展为模型判断 + 关键词兜底：用 `planner_llm` 判断计划是否只包含四个工具能完成的内容，返回 JSON `{feasible, unsupported_steps}`；JSON 解析失败时回退到关键词检测
- `plan_validator` 进一步要求模型把计划拆成 `plan_steps` 并标注每步对应的工具名（`get_weather`、`get_current_time`、`get_exchange_rate`、`calculate`），`tool` 为 `null` 的步骤算作不支持；实测 planner 把“中间价、离岸汇率、历史走势”写成“说明无法查询”的描述性步骤时，模型不会把它标成 `tool: null`，校验器不触发，属于预期行为
- `agent_node` 也增加输出过滤：检测到 `<｜｜DSML｜｜` 标记时截断到标记之前；截断后为空则返回“抱歉，我暂时无法完成这个查询”
- `limited_tools_condition` 改为按当前轮统计：只数最后一条 human 消息之后的 tool 消息，避免 `checkpointer` 模式下历史累积误触发上限
- LangGraph 版在 `tools` 和 `agent` 之间加入 `retry_condition` 条件边：检测最后一条 tool 消息是否含失败特征词，命中且当前轮工具调用次数未到 `MAX_TOOL_CALLS_BEFORE_GIVE_UP`（默认 4）时返回 `retry` 回到 agent 重试，次数耗尽则走 `give_up` 节点返回固定兜底回答
- `get_weather` 接入 wttr.in 真实天气接口，返回天气描述、温度、湿度；处理了超时和异常返回
- `get_exchange_rate` 接入 frankfurter 真实汇率接口，返回汇率和数据日期；处理超时和异常返回
- `get_current_time` 接入 timeapi.io 真实时区接口，参数改为 IANA 时区名，返回当地时间和星期；带 `MAX_RETRIES` 次重试
- `calculate` 计算器工具（纯本地，字符白名单 + `eval` 禁用内建函数），支持正常计算，非法字符、语法错误、括号不匹配时返回友好错误
- 工具失败行为对照：临时把 wttr.in 地址改为不存在的域名，手写版和 LangGraph 版均在工具返回错误后如实告知用户查询失败，未编造天气数据
- 代码结构整理：将 system 提示抽为 `SYSTEM_PROMPT` 变量，Agent 循环封装为 `run_agent(user_input, messages)` 函数
- 用 `register_tool` 和 `TOOLS` 列表统一管理工具函数与 schema，新增工具只需注册一项，`run_agent` 通过查表执行
- LangGraph 版也用 `TOOL_REGISTRY` 列表记录工具名、函数对象、描述，`tools = [t["func"] for t in TOOL_REGISTRY]` 自动生成工具列表
- 抽出 `tools_common.py` 共享模块，包含四个纯函数（`get_weather`、`get_current_time`、`get_exchange_rate`、`calculate`）、`log_tool` 装饰器、`FAILURE_KEYWORDS`、`SHARED_SYSTEM_PROMPT`、`PLANNER_PROMPT`、`PLAN_VALIDATOR_PROMPT`，以及可配置阈值常量
- 抽出 `SHARED_SYSTEM_PROMPT` 作为两个版本公共的 system 提示：手写版 `SYSTEM_PROMPT` 直接引用它，LangGraph 版的 `agent_node` 在此基础上追加“按计划执行”“禁止输出工具调用语法”等专属约束
- 手写版代码按三块分区整理：`1. 工具定义区`、`2. 提示词配置区`、`3. 循环与运行区`
- LangGraph 版也按三块分区整理：`1. 工具定义区`、`2. 提示词与节点配置区`、`3. 图构建与运行区`
- 两个版本的工具调用都加了日志：手写版在 `run_agent` 里打印，LangGraph 版通过 `@log_tool` 装饰器打印，格式均为 `[工具日志] 工具名 | 参数 | 耗时 | 结果摘要`
- API Key 通过环境变量 `DEEPSEEK_API_KEY` 读取，不再硬编码在代码中
- LangGraph 版四个 `@tool` 函数已与手写版同步（三个真实 API + 一个本地计算器），API Key 同样改为环境变量读取
- 添加独立的启动说明 `SETUP.md`
- `test_tools.py` 用 `unittest.mock.patch` 替换 `requests.get`，为三个外部工具构造假的 JSON 响应，覆盖正常、异常、超时分支；`calculate` 作为纯本地函数直接测试正常和非法输入（共 12 个测试），运行耗时 0.002s
- `test_agent.py` 集成测试：用 `patch.object(weather_agent, "OpenAI", ...)` mock 模型客户端、构造两轮假响应（第一轮请求工具，第二轮给最终回答），mock 天气数据，验证 `run_agent` 完整链路；完全离线可跑，耗时 0.001s
- 新增 `test_agent_langgraph.py`：用 `patch.object` mock `planner_llm` 和 `llm`，验证 LangGraph 版完整图链路；CI 设置 `DEEPSEEK_API_KEY: "dummy-key-for-ci"` 让 `ChatOpenAI` 初始化不报 `Missing credentials`
- 添加统一命令行入口 `run.py`，接受 `handwritten` 或 `langgraph` 参数，自动检测并使用 PyCharm venv 的 Python 启动对应脚本
- 添加 GitHub Actions 工作流 `.github/workflows/test.yml`，push 到 main 或 PR 时自动运行 `test_tools.py`、`test_agent.py` 和 `test_agent_langgraph.py`
- 将 `OpenAI` 客户端初始化从 `weather_agent.py` 模块顶层移入 `run_agent`，避免导入模块时触发认证
- 两个版本的主循环都加 `if __name__ == "__main__":` 保护，模块被导入时不会启动交互循环
- README 添加 CI 状态徽章和 Release 徽章，每次 push 后可直观看到工作流是否通过
- 添加 MIT 许可证，并发布 `v1.0.0` Release
- `PLANNER_PROMPT` 和 `PLAN_VALIDATOR_PROMPT` 也抽到 `tools_common.py`，LangGraph 版的 `planner_node` 和 `plan_validator` 直接引用常量，改提示词只需动 `tools_common.py` 一处
- 新增 `calculate` 计算器工具，验证 `TOOLS` 注册表和 `TOOL_REGISTRY` 的可复用性：加工具只需写纯函数并在注册表加一项，两个版本同时生效；同时发现提示词常量和工具注册是两处独立维护，加工具需同步更新 `PLANNER_PROMPT` 和 `PLAN_VALIDATOR_PROMPT` 里的工具列表

## LangGraph 对照实现

`langgraph_demo.py` 用 LangGraph 复现了同样的 Agent，用于对照手写循环与框架封装的差异：

- 手写的 `messages` 列表 → `MessagesState` 自动管理状态
- 手写的 `if not msg.tool_calls: break` → `tools_condition` 条件边
- 手写的 `for tool_call in msg.tool_calls` 执行循环 → `ToolNode(tools)` 自动分发执行

**轮数上限实验**：通过自定义条件边 `limited_tools_condition`，统计 `role == "tool"` 的消息数，达到上限时返回 `END`。将上限临时设为 1 时，观察到模型在完成一次工具调用后无法进入“再决策”步骤，与手写版本 `range(1)` 的提前终止行为一致。后续发现 `checkpointer` 模式下按整个会话统计会误触发，改为按当前轮统计。

**多轮对话与工具对齐**：LangGraph 版本支持多轮对话，工具集已与手写版对齐（三个外部 API 工具 + 一个本地计算器）。

**system 提示与按轮裁剪同步**：LangGraph 版已同步 system 提示和按轮裁剪，在四轮测试中（北京、上海、温州天气 → 汇率呢）行为与手写版一致。

**checkpointer 实验**：用 `MemorySaver` + `thread_id` 替代手动传 `messages`，历史由框架自动管理。对比结论：手动传历史更直白、控制权在开发者手里；`checkpointer` 代码更干净，适合多用户服务端场景，但需要理解 `thread_id` 和持久化机制。

**planner 节点实验**：在 `agent` 之前加入 `planner_node`，强制模型先输出查询计划再执行。与仅靠 system 提示相比，节点约束实现了显式的“先规划再执行”。

**plan_validator 节点实验**：在 `planner` 和 `agent` 之间加入 `plan_validator`，从纯关键词检测扩展为模型判断 + 关键词兜底。实测用户明确要求查“中间价和离岸汇率、历史走势”时，planner 仍会把部分越界内容写进计划，`plan_validator` 检测到并触发，agent 最终只查了即时汇率、如实说明了限制。后续增加 `plan_steps` 和 `tool: null` 检查，但计划只写“说明无法查询 X”这类描述性步骤时，校验器不会触发，属于预期行为。

**工具失败与重试实验**：临时把 wttr.in 地址改为不存在的域名，模拟工具失败。手写版和 LangGraph 版均在工具返回错误后如实告知用户查询失败。LangGraph 版触发 `retry_condition` 的“检测到工具失败，返回 retry”，agent 看到失败结果后如实回答；把重试上限临时改为 1 后触发“重试耗尽，返回 give_up”，返回固定兜底回答。

**相同测试序列下的行为对比**：手写版和 LangGraph 版在“北京天气 → 汇率呢”时行为一致，都正确追问货币对。在“那上海呢”这种指代不明确的问题上出现差异：手写版倾向于猜测用户意图并混合回答；LangGraph 版因有 `planner` 节点，先输出“不确定指哪一项”的计划，再由 agent 列出选项请用户澄清，行为更克制。

## 踩过的坑

- **`NameError: name 'final_answer' is not defined`**：`final_answer = None` 的初始化位置不对或丢失。
- **最大轮数设为 1 时没有最终输出**：模型第一轮只请求调用工具，需要第二轮才能基于工具结果生成回答。
- **曾接入 OpenWeatherMap 真实 API**：国内网络访问不稳定，频繁超时，最终改用 wttr.in。
- **真实天气数据与模拟数据差异大**：接入 wttr.in 后，北京实测为“烟霾，-6°C，湿度 69%”，而非模拟数据的“晴，25°C”。
- **真实汇率数据与模拟数据差异大**：接入 frankfurter 后，USD→CNY 返回 6.7118，而非模拟数据的 7.25。
- **timeapi.io 的返回字段是下划线风格**：`date_time`、`day_of_week`，不是驼峰。
- **timeapi.io 的 API 路径需要 `/api/v1/` 前缀**：少了 `v1` 会返回错误。
- **timeapi.io 偶发失败**：连续测试中偶尔返回错误，即使加重试也无法完全消除。agent 会如实告知错误，不会编造时间。
- **API Key 泄露到 GitHub 历史**：早期提交中硬编码了真实 Key，用 `git-filter-repo --replace-text` 重写全部提交将其替换为 `REDACTED-KEY`，再强制推送。**Key 本身必须先在平台上撤销**。
- **`purge-rules.txt` 残留导致 Key 再次泄露**：清理用的规则文件本身包含真实 Key，被提交进仓库。用 `git_filter_repo --invert-paths --path purge-rules.txt` 从所有历史中删除该文件，再强推。`diff.txt` 也同样处理。
- **`git-filter-repo` 会自动移除 `origin` 远程**：清理后需要重新 `git remote add origin ...`，并重新设置分支跟踪。
- **API Key 改为环境变量后报 Missing credentials**：设置环境变量后没有重启 PyCharm/终端。
- **DeepSeek 余额不足导致 402**：`Insufficient Balance` 是账户余额用完。
- **本地与远程同时修改同一文件导致合并冲突**：手动删除冲突标记、保留需要的代码后重新提交解决。
- **GitHub HTTPS 推送连接被重置**：改用 SSH over 443 后推送稳定。
- **实验值忘记恢复**：把 LangGraph 轮数上限临时改成 1 做实验后，忘记改回 5 就提交了。
- **多轮记忆可能引入上下文干扰**：先问“北京天气”再问“汇率呢”，手写版在长历史下把“北京”错误关联到汇率查询上。
- **裁剪阈值影响模型行为**：阈值设为 4 时，模型丢失上一轮天气上下文；阈值设为 20 时，模型保留上下文并自行补全默认货币对。
- **`@tool` 装饰器要求 docstring**：LangGraph 版添加汇率工具时，函数缺少 docstring 导致 `ValueError`。
- **`@log_tool` 必须放在 `@tool` 下面**：装饰器从下往上应用，顺序反过来日志不生效或报错。
- **system 提示能约束补全倾向**：加入“必须追问货币对”的 system 提示后，模型停止调用工具并明确追问。
- **裁剪逻辑混用字典和对象取 role**：用 `(m["role"] if isinstance(m, dict) else m.role)` 统一取 role。
- **按轮裁剪的边界**：`MAX_ROUNDS = 1` 时仍保留上一轮完整问答，指代能力不会完全丢失。
- **`compile` 后加边无效**：所有节点和边必须在 `compile` 之前定义，`compile` 只调用一次。
- **`agent_node` 里嵌套调用 `llm.invoke`**：正确写法是 `llm.invoke([system_msg] + state["messages"])`。
- **工具描述中的中文示例影响参数填写**：汇率工具的 `description` 写了“比如美元兑人民币”，模型把参数填成了中文；明确要求 ISO 4217 三字母代码后修复。
- **`planner_node` 里打印语句位置错误**：打印语句必须放在赋值之后。
- **`planner_node` 输出工具调用标记**：在 planner 提示中明确禁止工具调用语法和 XML 标记后，输出变为纯自然语言，但偶发。
- **模型在工具失败时自行推算**：加入“不得自行推算或补全”的 system 提示后，模型如实返回“没有数据”。
- **`planner` 过度规划导致 agent 追问口径**：在 planner 提示中明确禁止追问后，agent 恢复直接调用工具。
- **`planner` 规划工具不支持的内容**：在 planner 提示中明确列出工具能力边界后，planner 只输出可执行步骤。
- **`git pull` 时 vim 编辑器不可用**：可用 `git commit -m "merge"` 手动完成合并提交。
- **`run_agent` 里 `return` 缩进错误**：`return` 写在 `for` 循环内部导致第一轮就返回，`final_answer` 为 `None`。
- **`planner` 和 `agent` 偶发输出 `<｜｜DSML｜｜` 工具调用标记**：加强提示词并加输出过滤后有所缓解。
- **兜底计划最初过于模糊**：兜底句写成“查询计划：调用相关工具获取信息”，agent 没有发起工具调用；改成明确列出场景到工具的映射后修复。
- **`plan_validator` 的关键词检测有边界**：它只能拦住“计划要求查询不支持内容”，拦不住“计划自己说明不支持”。
- **模型校验器只能校验“计划里写了什么”**：用户要中间价，planner 降级成查汇率，校验器判定可行，agent 照做并说明限制。
- **`limited_tools_condition` 在 `checkpointer` 模式下误触发**：统计整个会话历史的 tool 消息数，连续对话几次后撞上限。改成只统计最后一条 human 消息之后的 tool 消息后解决。
- **工具失败时的错误信息会传给模型**：把 wttr.in 地址改为不存在的域名后，两个版本都如实告知“查询失败（DNS 解析失败）”，没有编造数据。
- **手写版工具调用次数上限的验证**：把 `tool_call_count > 5` 临时改成 `> 1`，确认在第一次工具调用后即停止，验证后改回 5。
- **整理代码结构时 URL 和字段名被改回旧版**：`get_current_time` 的 URL 一度写回大写的 `/Time/`，字段名写回 `dayOfWeek`。改回小写 `/time/` 和 `day_of_week` 后恢复正常。
- **重试条件边触发后 agent 可能不继续调工具**：`retry_condition` 检测到工具失败返回 `retry` 回到 agent，但 agent 可能判断“这是服务端问题，再试也没用”而直接给出失败回答。这是合理行为，不是 bug。
- **wttr.in 对未知城市不返回错误**：`get_weather("不存在的城市")` 返回的是模糊匹配的天气数据，不是错误字符串。工具函数不能依赖它校验城市名，测试断言也相应放宽为“返回字符串、不抛异常”。
- **`weather_agent.py` 被导入时会执行主循环**：模块底部的 `while True` 没有保护，导入时卡在 `input("你：")`，单元测试根本跑不起来。用 `if __name__ == "__main__":` 包裹主循环后解决。
- **`get_weather` 的 URL 被误改成 `wttr.in.in`**：导致工具返回 DNS 解析失败，触发 `retry_condition`。改回 `wttr.in` 后恢复正常。
- **测试最初依赖真实 API**：7 个测试跑 20 多秒，且外部接口波动会导致失败。把全部测试改为 `@patch("requests.get")` + `MagicMock` 后，8 个测试耗时降到 0.002 秒。
- **手写版重试路径未触发兜底**：把 wttr.in 地址改错后，agent 判断“域名解析失败”不可重试，直接给出失败回答，`retry_count` 只累计 1 次。
- **PowerShell 的 `python` 与 PyCharm venv 不一致**：`langchain_openai` 和 `langgraph` 只装在 venv 里，直接 `python langgraph_demo.py` 报 `ModuleNotFoundError`。用 `run.py` 统一入口或 venv 完整路径解决。
- **文件名带空格导致 Linux CI 找不到文件**：本地 `weather _agent.py` 带空格，仓库里是 `weather_agent.py`。Linux 区分文件名，CI 找不到文件。重命名并统一所有引用后解决。
- **PowerShell `Set-Content` 破坏 UTF-8 中文**：批量替换文件名时没指定编码，把 `test_tools.py`、`run.py`、`SETUP.md` 里的中文破坏成乱码。用 `git restore` 恢复后，在 PyCharm 里手动编辑保存解决。
- **CI 里 `weather_agent.py` 导入时触发 `OpenAI()` 初始化**：模块顶层的 `client = OpenAI(api_key=os.environ.get("DEEPSEEK_API_KEY"))` 在 GitHub Actions 里因为没有该环境变量，直接抛 `Missing credentials`。把客户端初始化移入 `run_agent` 函数内部后，导入模块不再触发认证，CI 跑通。
- **PyCharm 终端自动激活 `.venv`**：即使删了 `HomeFiles\.venv`，PyCharm 终端仍显示 `(.venv)`，因为 `Settings → Tools → Terminal → 激活 virtualenv` 默认勾选。取消勾选并重开终端后，提示符不再带 venv。
- **PyCharm 删除 `.venv` 后弹窗报错**：删掉 `HomeFiles\.venv` 后 PyCharm 找不到旧解释器路径，弹窗“未找到环境”。把项目解释器改为系统 Python 或重新配置后解决。
- **GitHub Actions 的 Node.js 20 弃用警告**：`actions/checkout@v4`、`actions/setup-python@v5` 会提示 Node 20 弃用，但不影响测试结果，可忽略。
- **PyCharm 里的 venv 与系统 Python 不一致**：直接点 PyCharm 运行 `langgraph_demo.py` 报 `ModuleNotFoundError: No module named 'langgraph'`，因为 `HomeFiles\.venv` 里没装；而 `python run.py langgraph` 会用 `PyCharmHome\.venv`（有依赖）。用统一入口或给对应 venv 装包解决。
- **把硬编码阈值抽成配置常量**：`retry_count >= 2` 和 `tool_count >= 4` 原本写死在两个文件里，修改阈值要动两处。抽到 `tools_common.py` 的 `MAX_RETRIES` 和 `MAX_TOOL_CALLS_BEFORE_GIVE_UP` 后，两个版本统一引用。
- **抽共享模块时丢了 `get_current_time` 的重试逻辑**：`langgraph_demo.py` 原来有 `for attempt in range(2)` 的重试，抽到 `tools_common.py` 后没保留，两个版本的时间查询都不再重试。后续在共享模块里补回了基于 `MAX_RETRIES` 的重试。
- **集成测试里 `patch("weather_agent.OpenAI")` 不生效**：动态加载模块后 patch 目标没有命中，`OpenAI is mock? False`。改用 `patch.object(weather_agent, "OpenAI", return_value=mock_client)` 在 `with` 块内替换模块属性，mock 生效，测试耗时 0.001 秒。
- **测试方法签名与装饰器不匹配**：删掉 `@patch("weather_agent.OpenAI")` 后函数签名还留着 `mock_openai` 参数，报 `TypeError: takes 2 positional arguments but 3 were given`。删掉多余参数后解决。
- **`plan_validator` 的 `tool: null` 检查对“说明无法查询”不触发**：planner 把“中间价、离岸汇率、历史走势”写成“说明工具无法查询”的描述性步骤时，模型不会把它标成 `tool: null`，校验器不触发，属于预期行为——planner 第一层约束已经收敛，校验器是兜底。
- **加工具时提示词常量没同步**：注册了 `calculate` 后，`PLANNER_PROMPT` 和 `PLAN_VALIDATOR_PROMPT` 里还写着“只有三个工具可用”，planner 输出“三个工具都无法完成计算”。同步更新两处提示词里的工具列表后恢复正常。

## 版本

当前稳定版：`v1.0.0`（多工具 Agent 完整版）。发布说明见 [Releases](https://github.com/chuxid/weather-agent--demo/releases)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## 下一步

- 把两个版本的公共图结构/循环结构也抽成共享模块
- 考虑给 `plan_validator` 加一个“重试后仍无法执行则直接 give_up”的分支
- 发布 `v1.1.0`：包含 `calculate` 工具、LangGraph 集成测试、依赖管理和提示词常量抽取等迭代

## 许可证

本项目采用 MIT 许可证。