"""Exercise parsing without importing crawler or network dependencies."""
import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch


def load_analyzer():
    path = Path(__file__).resolve().parents[1] / "trendradar/ai/analyzer.py"
    spec = importlib.util.spec_from_file_location("analysis_under_test", path)
    module = importlib.util.module_from_spec(spec)
    client = ModuleType("trendradar.ai.client")
    client.AIClient = object
    with patch.dict(sys.modules, {spec.name: module, client.__name__: client}):
        spec.loader.exec_module(module)
    return module.AIAnalyzer.__new__(module.AIAnalyzer)


class AnalysisOutput(unittest.TestCase):
    def setUp(self):
        self.analyzer = load_analyzer()

    def test_reject_invalid_reports(self):
        for raw in ("{}", "[]", '{"core_trends":123}', '{"core_trends":',
                    '{"core_trends":"  "}', '{"core_trends":"ok","signals":[]}'):
            with self.subTest(raw=raw):
                result = self.analyzer._parse_response(raw)
                self.assertFalse(result.success)
                self.assertTrue(result.error)
                self.assertEqual(result.raw_response, raw)
                self.assertEqual(result.core_trends, "")

    def test_fenced_report(self):
        tick = chr(96) * 3
        result = self.analyzer._parse_response(tick + 'json\n{"core_trends":" 晚间开放 "}\n' + tick)
        self.assertTrue(result.success)
        self.assertEqual(result.core_trends, "晚间开放")
