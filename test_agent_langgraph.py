import importlib.util
import unittest
from unittest.mock import patch, MagicMock
from langchain_core.messages import AIMessage

spec = importlib.util.spec_from_file_location("langgraph_demo", "langgraph_demo.py")
langgraph_demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(langgraph_demo)


class TestLangGraphFlow(unittest.TestCase):
    @patch("requests.get")
    def test_full_weather_flow(self, mock_get):
        # 1. mock 天气工具返回
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "current_condition": [{
                "lang_zh": [{"value": "晴"}],
                "temp_C": "25",
                "humidity": "40"
            }]
        }
        mock_get.return_value = mock_response

        # 2. mock planner_llm：返回一条普通 AIMessage（规划文本）
        planner_reply = AIMessage(content="查询北京当前天气。")
        mock_planner = MagicMock()
        mock_planner.invoke.return_value = planner_reply

        # 3. mock llm：第一轮请求工具，第二轮给最终回答
        tool_call_msg = AIMessage(
            content="",
            tool_calls=[{"name": "get_weather", "args": {"city": "北京"}, "id": "call_1"}]
        )
        final_msg = AIMessage(content="北京今天晴，25°C。")
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = [tool_call_msg, final_msg]

        # 4. patch 模块里的两个模型对象
        with patch.object(langgraph_demo, "planner_llm", mock_planner), \
             patch.object(langgraph_demo, "llm", mock_llm):
            result = langgraph_demo.app.invoke(
                {"messages": [{"role": "user", "content": "北京天气怎么样"}]},
                config={"configurable": {"thread_id": "test-1"}}
            )

        final_answer = result["messages"][-1].content
        self.assertIn("晴", final_answer)
        self.assertIn("25", final_answer)


if __name__ == "__main__":
    unittest.main()