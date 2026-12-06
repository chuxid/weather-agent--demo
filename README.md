# 天气查询 Agent（手写工具调用循环）

这个项目记录了我从零手写 Agent 工具调用循环，到用 LangGraph 对照实现，再到扩展为三工具 Agent 的完整过程。每个技术点后面都有对应的真实调试记录。

## 项目做什么

用户提问时，模型会判断是否需要调用工具。目前支持三个工具：`get_weather` 查询天气，`get_current_time` 查询当前时间，`get_exchange_rate` 查询两种货币之间的汇率。模型可以在一轮里同时请求多个工具，代码执行后将结果回传，模型再基于结果生成自然语言回答。整个过程用一个 `for` 循环驱动，最大 5 轮，防止死循环。

当前 `get_weather` 和 `get_exchange_rate` 使用模拟数据，真实 API 调用逻辑保留在提交历史中。

## 怎么运行

1. 安装依赖：`pip install openai`
2. 将代码中的 `your_deepseek_api_key` 替换为真实的 DeepSeek API Key
3. 运行 `weather _agent.py`

## 技术点

- 手写工具调用循环，未使用 LangChain、LangGraph 等框架
- 用 JSON Schema 描述工具参数，模型输出结构化的 `tool_calls`
- 通过 `tool_call_id` 将工具结果与模型请求对应
- 支持多工具调用：模型可在同一轮请求多个工具，代码遍历 `msg.tool_calls` 逐个执行
- 设置最大轮数（`range(5)`）作为终止条件
- 支持三个工具（天气、时间、汇率），模型可根据问题在同一轮请求多个不同工具
- 汇率工具带方向性参数，模型能正确理解“人民币兑欧元”应填为 `CNY → EUR`

## LangGraph 对照实现

`langgraph_demo.py` 用 LangGraph 复现了同样的双工具 Agent，用于对照手写循环与框架封装的差异：

- 手写的 `messages` 列表 → `MessagesState` 自动管理状态
- 手写的 `if not msg.tool_calls: break` → `tools_condition` 条件边
- 手写的 `for tool_call in msg.tool_calls` 执行循环 → `ToolNode(tools)` 自动分发执行

**轮数上限实验**：通过自定义条件边 `limited_tools_condition`，统计 `role == "tool"` 的消息数，达到上限时返回 `END`，实现了与手写循环 `range(5)` 等价的显式轮数控制。将上限临时设为 1 时，观察到模型在完成一次工具调用后无法进入“再决策”步骤，与手写版本 `range(1)` 的提前终止行为一致。映射行使用 `{"tools": "tools", "__end__": END}` 显式字符串键，避免 `END` 常量作为键时的解析歧义。

## 踩过的坑

- **`NameError: name 'final_answer' is not defined`**：`final_answer = None` 的初始化位置不对或丢失，导致循环结束后打印时变量不存在。修复方式是把它放在循环之前、与 `messages` 平级。
- **最大轮数设为 1 时没有最终输出**：模型第一轮只请求调用工具，需要第二轮才能基于工具结果生成回答。这说明轮数上限至少要能容纳“决策—执行—再决策”的完整往复。
- **曾接入 OpenWeatherMap 真实 API**：国内网络访问不稳定，频繁超时，最终改回模拟数据以保证流程可稳定演示。真实 API 调用逻辑保留在提交历史中。
- **API Key 占位符未替换导致 401**：本地运行前需把 `your_deepseek_api_key` 换成真实 Key；推送到 GitHub 前再换回占位符，避免泄露。
- **本地与远程同时修改同一文件导致合并冲突**：在 GitHub 网页编辑过 `weather _agent.py` 后，本地又加了新工具，`git pull` 时产生冲突。手动删除 `<<<<<<<`、`=======`、`>>>>>>>` 标记、保留需要的代码后，重新 `git add` 和 `git commit` 解决。
- **GitHub HTTPS 推送连接被重置**：国内网络访问 `github.com:443` 时通时断，报错 `Recv failure: Connection was reset` 或 `Could not connect to server`。改用 SSH over 443（远程地址设为 `ssh://git@ssh.github.com:443/chuxid/weather-agent--demo.git`）后推送稳定。
- **实验值忘记恢复**：把 LangGraph 轮数上限临时改成 1 做实验后，忘记改回 5 就提交了。补救方式是改回后单独提交一次。教训是提交前用 `git diff` 看一眼改动，避免把临时实验值带进正式版本。
- **汇率工具仅模拟单向数据**：测试“人民币兑欧元”反向提问时，工具返回“没有数据”，模型主动解释了原因并建议查询反向汇率。这说明工具返回的失败信息会直接影响模型的后续建议，工具的错误信息设计也是 Agent 体验的一部分。
