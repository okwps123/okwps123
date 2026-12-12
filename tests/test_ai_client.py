import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

path = Path(__file__).resolve().parents[1] / "trendradar/ai/client.py"
spec = importlib.util.spec_from_file_location("ai_client", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.sdk = MagicMock()
        self.legacy = MagicMock()
        modules = patch.dict(sys.modules, openai=self.sdk, litellm=self.legacy)
        modules.start()
        self.addCleanup(modules.stop)
        self.create = self.sdk.OpenAI.return_value.__enter__.return_value.responses.create
        self.create.return_value.status = "completed"
        self.create.return_value.output_text = "摘要"
        self.messages = [{"role": "user", "content": "新闻"}]
        self.client = module.AIClient({"MODEL": module.ASTRA_MODEL, "API_KEY": "fixture"})

    def test_responses(self):
        self.assertEqual(self.client.chat(self.messages, max_tokens=800, temperature=1), "摘要")
        self.create.assert_called_once_with(model="gpt-6.3-astra", input=self.messages,
                                            max_output_tokens=800, store=False)
        self.legacy.completion.assert_not_called()

    def test_custom_endpoint_and_limits(self):
        self.client.api_base = "https://example.invalid/v1"
        self.client.chat(self.messages, timeout=20, num_retries=0, max_tokens=0)
        self.sdk.OpenAI.assert_called_once_with(api_key="fixture", base_url=self.client.api_base,
                                               timeout=20, max_retries=0)
        self.assertNotIn("max_output_tokens", self.create.call_args.kwargs)

    def test_partial(self):
        self.create.return_value.status = "incomplete"
        with self.assertRaises(ValueError):
            self.client.chat(self.messages)

    def test_empty(self):
        self.create.return_value.output_text = " "
        with self.assertRaises(ValueError):
            self.client.chat(self.messages)

    def test_fallback_config(self):
        self.client.fallback_models = ["other/model"]
        with self.assertRaises(ValueError):
            self.client.chat(self.messages)
        self.create.assert_not_called()

    def test_default(self):
        choice = MagicMock()
        choice.message.content = "ok"
        self.legacy.completion.return_value.choices = [choice]
        self.assertEqual(module.AIClient({}).chat(self.messages), "ok")
        self.assertEqual(self.legacy.completion.call_args.kwargs["model"], "deepseek/deepseek-chat")
        self.create.assert_not_called()

    def test_structured_report(self):
        self.client.chat(self.messages, report_fields=("a", "b"))
        fmt = self.create.call_args.kwargs["text"]["format"]
        self.assertTrue(fmt["strict"])
        self.assertEqual(fmt["schema"]["required"], ["a", "b"])
        self.assertFalse(fmt["schema"]["additionalProperties"])

    def test_explicit_endpoint_opt_in(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertTrue(self.client.structured_analysis)
            self.client.api_base = "https://example.invalid/v1"
            self.assertFalse(self.client.structured_analysis)
            with patch.dict("os.environ", AI_STRICT_REPORT="1"):
                self.assertTrue(self.client.structured_analysis)

    def test_refusal_even_with_text(self):
        item, part = MagicMock(), MagicMock()
        item.type, part.type = "message", "refusal"
        item.content = [part]
        self.create.return_value.output = [item]
        with self.assertRaisesRegex(ValueError, "拒绝"):
            self.client.chat(self.messages)
