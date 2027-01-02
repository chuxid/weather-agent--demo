import importlib.util
import unittest
from unittest.mock import patch, MagicMock
import requests

spec = importlib.util.spec_from_file_location("weather_agent", "weather_agent.py")
weather_agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weather_agent)


def _mock_response(json_data, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    return resp


class TestWeatherTool(unittest.TestCase):
    @patch("requests.get")
    def test_normal_city(self, mock_get):
        mock_get.return_value = _mock_response({
            "current_condition": [{
                "lang_zh": [{"value": "晴"}],
                "temp_C": "25",
                "humidity": "40"
            }]
        })
        result = weather_agent.get_weather("北京")
        self.assertIn("晴", result)
        self.assertIn("25", result)

    @patch("requests.get")
    def test_unknown_city(self, mock_get):
        mock_get.return_value = _mock_response({
            "current_condition": [{
                "lang_zh": [{"value": "Patchy rain nearby"}],
                "temp_C": "19",
                "humidity": "65"
            }]
        })
        result = weather_agent.get_weather("不存在的城市")
        self.assertIsInstance(result, str)

    @patch("requests.get")
    def test_empty_city(self, mock_get):
        mock_get.return_value = _mock_response({
            "current_condition": [{
                "lang_zh": [{"value": "晴"}],
                "temp_C": "20",
                "humidity": "50"
            }]
        })
        result = weather_agent.get_weather("")
        self.assertIsInstance(result, str)

    @patch("requests.get")
    def test_weather_timeout(self, mock_get):
        mock_get.side_effect = requests.exceptions.Timeout
        result = weather_agent.get_weather("北京")
        self.assertIn("超时", result)

class TestTimeTool(unittest.TestCase):
    @patch("requests.get")
    def test_normal_timezone(self, mock_get):
        mock_get.return_value = _mock_response({
            "date_time": "2026-12-18T12:00:00+08:00",
            "day_of_week": "Friday"
        })
        result = weather_agent.get_current_time("Asia/Shanghai")
        self.assertIn("Asia/Shanghai", result)

    @patch("requests.get")
    def test_invalid_timezone(self, mock_get):
        mock_get.return_value = _mock_response({})
        result = weather_agent.get_current_time("Not/AZone")
        self.assertIn("没有", result)


class TestExchangeRateTool(unittest.TestCase):
    @patch("requests.get")
    def test_normal_pair(self, mock_get):
        mock_get.return_value = _mock_response({
            "rates": {"CNY": 6.71},
            "date": "2026-12-17"
        })
        result = weather_agent.get_exchange_rate("USD", "CNY")
        self.assertIn("USD", result)
        self.assertIn("6.71", result)

    @patch("requests.get")
    def test_invalid_pair(self, mock_get):
        mock_get.return_value = _mock_response({"rates": {}})
        result = weather_agent.get_exchange_rate("XXX", "YYY")
        self.assertIn("没有", result)

class TestCalculateTool(unittest.TestCase):
    def test_normal_expression(self):
        result = weather_agent.calculate("(23 + 45) * 2")
        self.assertIn("136", result)

    def test_invalid_characters(self):
        result = weather_agent.calculate("__import__('os').system('dir')")
        self.assertIn("只能包含", result)

    def test_syntax_error(self):
        result = weather_agent.calculate("1 + * 2")
        self.assertIn("计算出错", result)

    def test_unbalanced_parentheses(self):
        result = weather_agent.calculate("(1 + 2")
        self.assertIn("计算出错", result)

if __name__ == "__main__":
    unittest.main()

