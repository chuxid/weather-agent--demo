import importlib.util
import unittest

# 动态加载 weather _agent.py（文件名有空格，不能直接 import）
spec = importlib.util.spec_from_file_location("weather_agent", "weather _agent.py")
weather_agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weather_agent)


class TestWeatherTool(unittest.TestCase):
    def test_normal_city(self):
        result = weather_agent.get_weather("北京")
        self.assertIsInstance(result, str)
        self.assertTrue("温度" in result or "出错" in result or "超时" in result)

    def test_unknown_city(self):
        result = weather_agent.get_weather("不存在的城市")
        self.assertIsInstance(result, str)

    def test_empty_city(self):
        result = weather_agent.get_weather("")
        self.assertIsInstance(result, str)


class TestTimeTool(unittest.TestCase):
    def test_normal_timezone(self):
        result = weather_agent.get_current_time("Asia/Shanghai")
        self.assertIsInstance(result, str)
        self.assertTrue("Asia/Shanghai" in result or "出错" in result or "超时" in result)

    def test_invalid_timezone(self):
        result = weather_agent.get_current_time("Not/AZone")
        self.assertIsInstance(result, str)
        self.assertTrue("没有" in result or "出错" in result or "超时" in result)


class TestExchangeRateTool(unittest.TestCase):
    def test_normal_pair(self):
        result = weather_agent.get_exchange_rate("USD", "CNY")
        self.assertIsInstance(result, str)
        self.assertTrue("USD" in result or "出错" in result or "超时" in result)

    def test_invalid_pair(self):
        result = weather_agent.get_exchange_rate("XXX", "YYY")
        self.assertIsInstance(result, str)
        self.assertTrue("没有" in result or "出错" in result or "超时" in result)


if __name__ == "__main__":
    unittest.main()