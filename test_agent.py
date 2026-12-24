import importlib.util
import unittest
import os
from unittest.mock import patch, MagicMock

SKIP_AGENT_TEST = not os.environ.get("DEEPSEEK_API_KEY")

# 动态加载 weather_agent.py
spec = importlib.util.spec_from_file_location("weather_agent", "weather_agent.py")
weather_agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weather_agent)


class TestRunAgent(unittest.TestCase):
    @unittest.skipIf(SKIP_AGENT_TEST, "DEEPSEEK_API_KEY 未设置，跳过集成测试")
    @patch("requests.get")
    def test_full_weather_flow(self, mock_get):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "current_condition": [{
                "lang_zh": [{"value": "晴"}],
                "temp_C": "25",
                "humidity": "40"
            }]
        }
        mock_get.return_value = mock_response

        messages = []
        final_answer, messages = weather_agent.run_agent("北京天气怎么样", messages)

        self.assertIn("晴", final_answer)
        self.assertIn("25", final_answer)
        self.assertIn("40", final_answer)

if __name__ == "__main__":
    unittest.main()