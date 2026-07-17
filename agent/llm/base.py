from dataclasses import dataclass
from typing import Optional, List, Dict, Any


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: Optional[List[Dict]] = None
    raw: Optional[Dict[str, Any]] = None

class LLMInterface:
    def __init__(self, api_key, model, base_url=None, max_tokens=2048):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.max_tokens = max_tokens

    def chat(self, messages: list, tools: list = None) -> LLMResponse:
        """
        核心方法：发送对话请求，返回 LLMResponse

        messages 格式（OpenAI 标准）：
        [
            {"role": "system", "content": "你是一个助手..."},
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！有什么可以帮你的？"}
        ]

        tools 格式（OpenAI Function Calling 标准）：
        [
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "读取文件",
                    "parameters": {...}
                }
            }
        ]
        """
        raise NotImplementedError("子类必须实现 chat 方法")