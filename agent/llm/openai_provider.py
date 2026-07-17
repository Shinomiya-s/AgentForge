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
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=self.max_tokens,  # 用 self 的，不是 llm_config
                timeout=30,  # 最多等 30 秒
            )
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
        # 2. 把返回结果解析出来
        response.choices[0].message.content  # LLM 的文本回复
        response.model  # 实际使用的模型名
        response.usage.total_tokens  # 总共用了多少 token（计费用）
        # 3. 包装成 LLMResponse 返回
        return LLMResponse(
            content=response.choices[0].message.content,
            raw=response.model_dump()  # 把整个对象转成 dict，存到 raw 里备用
        )