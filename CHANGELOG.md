# Changelog

## [Unreleased]

## [1.1.0] - 2027-01-03

### Added
- `plan_validator` 增加 `plan_steps` 和 `tool: null` 检查，把计划拆成步骤并标注对应工具
- `SHARED_SYSTEM_PROMPT` 抽到 `tools_common.py`，手写版直接引用，LangGraph 版在其基础上追加专属约束
- `PLANNER_PROMPT` 和 `PLAN_VALIDATOR_PROMPT` 抽到 `tools_common.py`，LangGraph 版的 `planner_node` 和 `plan_validator` 直接引用常量
- `test_agent_langgraph.py`：LangGraph 版离线集成测试，mock 模型和工具，验证 `planner → plan_validator → agent → tools → agent` 完整链路
- `.gitignore` 和 `requirements.txt`：清理已跟踪的 `.idea`、`__pycache__`，依赖统一从 `requirements.txt` 安装
- CI 加入 `test_agent_langgraph.py`，并设置 `DEEPSEEK_API_KEY: "dummy-key-for-ci"` 让模块能初始化
- 新增 `calculate` 计算器工具（纯本地，字符白名单 + `eval` 禁用内建函数），手写版和 LangGraph 版均已注册
- `PLANNER_PROMPT` 和 `PLAN_VALIDATOR_PROMPT` 工具列表更新为四个工具（加入 `calculate`）
- `test_tools.py` 补充 `calculate` 计算器的正常和非法输入测试（非法字符、语法错误、括号不匹配），测试数从 8 增至 12

## [1.0.0] - 2026-12-28

### Added
- 手写版 Agent（`weather_agent.py`）：工具注册表、多轮对话、历史裁剪、失败检测与重试兜底
- LangGraph 对照版（`langgraph_demo.py`）：`planner` → `plan_validator` → `agent` → `tools` 图结构，`checkpointer` 管理状态，`retry_condition` 和 `give_up` 节点
- 共享模块（`tools_common.py`）：三个真实数据源工具（wttr.in、timeapi.io、frankfurter）、`log_tool` 装饰器、`FAILURE_KEYWORDS`、可配置阈值常量
- 离线测试：`test_tools.py`（8 个单元测试）+ `test_agent.py`（1 个集成测试）
- GitHub Actions CI：push 时自动运行全部测试
- 统一入口 `run.py`、启动说明 `SETUP.md`、MIT 许可证