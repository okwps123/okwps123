# coding=utf-8
"""
AI 客户端模块

基于 LiteLLM 的统一 AI 模型接口
支持 100+ AI 提供商（OpenAI、DeepSeek、Gemini、Claude、国内模型等）
"""

import os
from typing import Any, Dict, List, Optional

ASTRA_MODEL = "openai/gpt-6.3-astra"


class AIClient:
    """统一的 AI 客户端（基于 LiteLLM）"""

    def __init__(self, config: Dict[str, Any]):
        """
        初始化 AI 客户端

        Args:
            config: AI 配置字典
                - MODEL: 模型标识（格式: provider/model_name）
                - API_KEY: API 密钥
                - API_BASE: API 基础 URL（可选）
                - TEMPERATURE: 采样温度
                - MAX_TOKENS: 最大生成 token 数
                - TIMEOUT: 请求超时时间（秒）
                - NUM_RETRIES: 重试次数（可选）
                - FALLBACK_MODELS: 备用模型列表（可选）
        """
        self.model = config.get("MODEL", "deepseek/deepseek-chat")
        self.api_key = config.get("API_KEY") or os.environ.get("AI_API_KEY", "")
        self.api_base = config.get("API_BASE", "")
        self.temperature = config.get("TEMPERATURE", 1.0)
        self.max_tokens = config.get("MAX_TOKENS", 5000)
        self.timeout = config.get("TIMEOUT", 120)
        self.num_retries = config.get("NUM_RETRIES", 2)
        self.fallback_models = config.get("FALLBACK_MODELS", [])

    def chat(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> str:
        """
        调用 AI 模型进行对话

        Args:
            messages: 消息列表，格式: [{"role": "system/user/assistant", "content": "..."}]
            **kwargs: 额外参数，会覆盖默认配置

        Returns:
            str: AI 响应内容

        Raises:
            Exception: API 调用失败时抛出异常
        """
        # 构建请求参数
        if self.model == ASTRA_MODEL:
            return self._astra(messages, **kwargs)

        from litellm import completion
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self.temperature),
            "timeout": kwargs.get("timeout", self.timeout),
            "num_retries": kwargs.get("num_retries", self.num_retries),
        }

        # 添加 API Key
        if self.api_key:
            params["api_key"] = self.api_key

        # 添加 API Base（如果配置了）
        if self.api_base:
            params["api_base"] = self.api_base

        # 添加 max_tokens（如果配置了且不为 0）
        max_tokens = kwargs.get("max_tokens", self.max_tokens)
        if max_tokens and max_tokens > 0:
            params["max_tokens"] = max_tokens

        # 添加 fallback 模型（如果配置了）
        if self.fallback_models:
            params["fallbacks"] = self.fallback_models

        # 合并其他额外参数
        for key, value in kwargs.items():
            if key not in params:
                params[key] = value

        # 调用 LiteLLM
        response = completion(**params)

        # 提取响应内容
        if not response.choices:
            raise ValueError("AI 响应缺少候选内容")
        return self._require_text(response.choices[0].message.content)

    @staticmethod
    def _require_text(value: Any) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("AI 未返回有效文本")
        return value

    @property
    def structured_analysis(self) -> bool:
        """Enable strict reports on the native endpoint, opt in on compatible hosts."""
        default = "0" if self.api_base else "1"
        return self.model == ASTRA_MODEL and os.environ.get(
            "AI_STRICT_REPORT", default
        ).strip().lower() in {"1", "true", "yes"}

    def _astra(self, messages, **kwargs) -> str:
        """Use the Responses API directly to avoid legacy chat parameters."""
        from openai import OpenAI

        valid, error = self.validate_config()
        if not valid:
            raise ValueError(error)
        options = {
            "api_key": self.api_key,
            "base_url": self.api_base or "https://api.openai.com/v1",
            "timeout": kwargs.pop("timeout", self.timeout),
            "max_retries": kwargs.pop("num_retries", self.num_retries),
        }
        limit = kwargs.pop("max_tokens", self.max_tokens)
        kwargs.pop("temperature", None)
        report_fields = kwargs.pop("report_fields", None)
        if kwargs:
            raise ValueError("Astra 不支持这些参数: " + ", ".join(sorted(kwargs)))
        payload = {"model": ASTRA_MODEL.split("/", 1)[1], "input": messages, "store": False}
        if report_fields:
            payload["text"] = {"format": {
                "type": "json_schema", "name": "news_report", "strict": True,
                "schema": {
                    "type": "object", "additionalProperties": False,
                    "properties": {key: {"type": "string"} for key in report_fields},
                    "required": list(report_fields),
                },
            }}
        if limit and limit > 0:
            payload["max_output_tokens"] = limit
        with OpenAI(**options) as client:
            response = client.responses.create(**payload)
        if response.status != "completed":
            raise ValueError(f"Astra 响应未完成 ({response.status})")
        for item in response.output or []:
            if item.type == "message" and any(part.type == "refusal" for part in item.content):
                raise ValueError("模型拒绝生成本次内容")
        return self._require_text(response.output_text)

    def validate_config(self) -> tuple[bool, str]:
        """
        验证配置是否有效

        Returns:
            tuple: (是否有效, 错误信息)
        """
        if not self.model:
            return False, "未配置 AI 模型（model）"

        if self.model == ASTRA_MODEL and self.fallback_models:
            return False, "Astra 使用独立接口，请清空 fallback_models 或切回原模型"
        if not self.api_key:
            return False, "未配置 AI API Key，请在 config.yaml 或环境变量 AI_API_KEY 中设置"

        # 验证模型格式（应该包含 provider/model）
        if "/" not in self.model:
            return False, f"模型格式错误: {self.model}，应为 'provider/model' 格式（如 'deepseek/deepseek-chat'）"

        return True, ""
