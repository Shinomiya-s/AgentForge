from dataclasses import dataclass
from typing import Callable, Dict, Any

@dataclass
class ToolResult:
    success: bool           # True = 成功，False = 失败
    output: str = ""        # 成功时的返回内容（字符串，方便塞给 LLM）
    error: str = ""         # 失败时的错误信息

@dataclass
class Tool:
    name: str
    description:str
    parameters: dict     # JSON Schema
    function:Callable    # 实际执行函数

    def to_openai_format(self) -> Dict[str, Any]:
        """
        转换成 OpenAI Function Calling 需要的格式：
        {
            "type": "function",
            "function": {
                "name": ...,
                "description": ...,
                "parameters": ...
            }
        }
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }