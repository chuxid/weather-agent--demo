import importlib.util
import unittest
from unittest.mock import patch, MagicMock

spec = importlib.util.spec_from_file_location("weather_agent", "weather_agent.py")
weather_agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weather_agent)


class TestRunAgent(unittest.TestCase):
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

        # 2. mock 模型客户端：第一轮请求工具，第二轮给出最终回答
        mock_client = MagicMock()
        tool_call = MagicMock()
        tool_call.id = "call_1"
        tool_call.function.name = "get_weather"
        tool_call.function.arguments = '{"city": "北京"}'

        first_msg = MagicMock()
        first_msg.tool_calls = [tool_call]
        first_msg.content = None

        second_msg = MagicMock()
        second_msg.tool_calls = None
        second_msg.content = "北京今天晴，25°C。"

        first_resp = MagicMock()
        first_resp.choices = [MagicMock(message=first_msg)]
        second_resp = MagicMock()
        second_resp.choices = [MagicMock(message=second_msg)]

        mock_client.chat.completions.create.side_effect = [first_resp, second_resp]

        # 3. 用 patch.object 替换模块里的 OpenAI 属性
        with patch.object(weather_agent, "OpenAI", return_value=mock_client):
            messages = []
            final_answer, messages = weather_agent.run_agent("北京天气怎么样", messages)

        # 4. 断言
        self.assertEqual(final_answer, "北京今天晴，25°C。")
        self.assertEqual(mock_client.chat.completions.create.call_count, 2)
        self.assertTrue(any(m.get("role") == "tool" for m in messages if isinstance(m, dict)))


if __name__ == "__main__":
    unittest.main()