import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


def make_translator():
    path = Path(__file__).resolve().parents[1] / "trendradar/ai/translator.py"
    spec = importlib.util.spec_from_file_location("translation_under_test", path)
    module = importlib.util.module_from_spec(spec)
    client = ModuleType("trendradar.ai.client")
    client.AIClient = lambda config: SimpleNamespace(api_key="test")
    with patch.dict(sys.modules, {spec.name: module, client.__name__: client}):
        spec.loader.exec_module(module)
    return module.AITranslator({"ENABLED": True}, {})


class BatchAlignment(unittest.TestCase):
    def check_batch(self, reply, expected, inputs=None):
        translator = make_translator()
        translator._call_ai = Mock(return_value=reply)
        result = translator.translate_batch(inputs or ["甲", "乙", "丙"])
        translator._call_ai.assert_called_once()
        self.assertEqual([r.translated_text if r.success else None for r in result.results], expected)
        self.assertEqual(result.fail_count, expected.count(None))
        self.assertEqual(result.success_count + result.fail_count, result.total_count)
        self.assertTrue(all(r.error for r in result.results if not r.success))

    def test_missing_middle(self):
        self.check_batch("[3] C\n[1] A", ["A", None, "C"])

    def test_duplicate_and_out_of_range(self):
        self.check_batch("[1] A\n[2] B\n[2] X\n[9] D\n[3] C", ["A", None, "C"])

    def test_multiline_with_empty_input(self):
        self.check_batch("[2] B\nline two\n[1] A", ["A", "", "B\nline two"], ["甲", "", "乙"])

    def test_empty_result(self):
        self.check_batch("[1] A\n[2]\n[3] C", ["A", None, "C"])

    def test_unnumbered(self):
        self.check_batch("A\nB\nC", [None, None, None])
        self.check_batch("A", ["A"], ["甲"])
