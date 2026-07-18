import json

from .base import LLMInterface, LLMResponse
import openai


class OpenAICompatibleProvider(LLMInterface):
    def __init__(self, api_key, model, base_url=None, max_tokens=2048):
        super().__init__(api_key, model, base_url, max_tokens)  # 把 max_tokens 传给父类
        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

        # 初始化 openai 客户端
        # 注意：新版 openai 库（1.x）用 client = openai.OpenAI(...) 的方式
        # base_url 如果传了就用传的，没传就用默认（OpenAI 官方地址）
        self.client = openai.OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

    def chat(self, messages, tools=None):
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
        except openai.AuthenticationError:
            # API Key 错了
            return LLMResponse(content="错误：API Key 无效，请检查 config.yaml")
        except openai.APIConnectionError:
            # 网络问题
            return LLMResponse(content="错误：无法连接到 LLM 服务，请检查网络")
        except openai.NotFoundError as e:
            # 模型不存在
            return LLMResponse(content=f"错误：模型不存在，请检查 model ID。详情：{e}")
        except Exception as e:
            # 兜底
            return LLMResponse(content=f"未知错误：{e}")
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