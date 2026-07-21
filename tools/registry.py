from typing import Dict, Any

from .base import Tool, ToolResult


class ToolRegistry:
    def __init__(self):
        self.tools:dict[str,Tool]={}

    def register(self, tool: Tool):
        if tool.name in self.tools:
            raise ValueError(f"工具 '{tool.name}' 已被注册，不能重复注册")
        self.tools[tool.name] = tool

    def get_all_tools(self) -> list:
        return [tool.to_openai_format() for tool in self.tools.values()]

    def execute(self, name: str, parameters: Dict[str, Any]) -> ToolResult:
        """
        执行指定工具。

        步骤：
        1. 检查工具是否存在
        2. 如果存在，用 **parameters 解包调用 tool.function
        3. 捕获所有异常，包装成 ToolResult(success=False, error=...)
        4. 如果不存在，返回 ToolResult(success=False, error="工具 'xxx' 未找到")
        """
        tool = self.tools.get(name)  # .get() 不会抛 KeyError，找不到返回 None
        if tool is None:
            return ToolResult(success=False, error=f"工具 '{name}' 未找到")
        try:
            result = tool.function(**parameters)
            return result
        except Exception as e:
            return ToolResult(success=False, error=str(e))