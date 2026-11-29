import json
import time

from .base import LLMInterface, LLMResponse
import openai


class OpenAICompatibleProvider(LLMInterface):
    def __init__(self, api_key, model, base_url=None, max_tokens=2048):
        super().__init__(api_key, model, base_url, max_tokens)  # 把 max_tokens 传给父类
        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

    def chat(self, messages, tools=None, max_retries=3):
        """
        调用 LLM API，返回 LLMResponse

        关键 API：self.client.chat.completions.create(
            model=...,
            messages=...,
            tools=...,          # Phase 2 才用到，Phase 1 先不管
            temperature=0.7,    # 控制 creativity，0~1，越大越随机
            max_tokens=2048,    # 最大回复长度
        )
        """
        for attempt in range(max_retries):
            try:
                # 1. 调用 API
                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": self.max_tokens,
                    "timeout": 30,
                }
                if tools:
                    kwargs["tools"] = tools

                response = self.client.chat.completions.create(**kwargs)
                break
            except openai.AuthenticationError:
                # API Key 错了
                return LLMResponse(content="错误：API Key 无效，请检查 config.yaml")
            except openai.NotFoundError as e:
                # 模型不存在
                return LLMResponse(content=f"错误：模型不存在，请检查 model ID。详情：{e}")
            except Exception as e:
                raise
            # 解析消息
        message = response.choices[0].message
        content = message.content or ""

        # 解析 tool_calls（如果存在）
        tool_calls = None
        if hasattr(message, "tool_calls") and message.tool_calls:
            tool_calls = []
            for call in message.tool_calls:
                tool_calls.append({
                    "id": call.id,
                    "name": call.function.name,
                    "arguments": json.loads(call.function.arguments)
                })

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            raw=response.model_dump()
        )