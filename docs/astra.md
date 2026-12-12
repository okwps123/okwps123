# 热点分析和翻译使用 Astra

默认仍走 DeepSeek。启用前确认所选服务提供 `gpt-6.3-astra`、支持 Responses API 并且账号有权限。请核对计费。仅切换模型名称不会开通权限。

1. 更新依赖 `python -m pip install -r requirements.txt`。
2. 配置 `AI_MODEL=openai/gpt-6.3-astra`，将 `AI_API_KEY` 换成该服务的密钥。GitHub Actions 可使用同名仓库 Secrets。不要提交密钥。
3. 默认地址为 `https://api.openai.com/v1`。若使用兼容服务，在 `AI_API_BASE` 填写受信任的 API 根地址，不附加 `/responses`。务必检查旧地址，避免将新密钥发送给原供应商。清空 `ai.fallback_models`。
4. 先运行 `python -m unittest discover -s tests -p test_ai_client.py`。该测试离线模拟接口。上线前用一条非敏感新闻核对分析结果。

分析和翻译共享客户端。该模式不传 temperature，将 max_tokens 映射为 max_output_tokens（包含推理消耗），请求设置 store=false。若返回 incomplete，检查输出预算。若模型不可用，请同时恢复原模型、密钥、端点和备用列表。

## 批量翻译验收

所有模型共用编号匹配逻辑。多条新闻必须保留 `[1]`、`[2]` 等编号，顺序可以变化。缺失、重复和空译文会单独计为失败，保留原文供回退。整批未编号时无法判断对应关系，只有单条请求接受无编号回复。执行 `python -m unittest discover -s tests` 可离线检查。

## 五段报告校验

Astra 未指定自定义端点时，分析请求默认使用严格 JSON Schema。核心趋势、舆论、信号、RSS 和建议都必须提供非空文本。重复字段、缺失段落、拒绝和未完成回复不会标为成功。翻译调用仍使用文本。

自定义端点默认保留兼容模式，支持结构化输出时可设 `AI_STRICT_REPORT=1`。自定义模板或端点不支持该格式时设为 `0`。不会在失败后自动追加一次普通生成请求。结构校验无法确认新闻真实性。
