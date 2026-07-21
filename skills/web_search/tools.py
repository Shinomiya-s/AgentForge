from ddgs import DDGS

from tools.base import Tool, ToolResult


def search_web_impl(query: str, max_results: int = 5) -> ToolResult:
    """
    使用 DuckDuckGo 搜索网页。

    实现步骤：
    1. 用 DDGS().text(query, max_results=max_results) 获取结果
    2. 如果结果为空，返回 ToolResult(success=False, error="未找到搜索结果")
    3. 遍历结果，每条格式化为 "序号. 标题\n   链接: xxx\n   摘要: xxx"
    4. 拼接所有结果，返回 ToolResult(success=True, output=拼接文本)
    5. try/except 捕获异常（Timeout、网络错误等）
    """
    try:
        results=DDGS().text(query,max_results=max_results)
        lines = []
        for i, result in enumerate(results, 1):
            # 截断 body
            body = result.get("body", "")
            if len(body) > 200:
                body = body[:200] + "..."
            # 拼一条结果，注意引号用单引号
            line = f"{i}. {result.get('title')}\n   链接: {result.get('href')}\n   摘要: {body}"
            lines.append(line)
        # 3. 判断是否为空
        if not lines:
            return ToolResult(success=False, error="未找到搜索结果")
        # 4. 返回
        output = "\n\n".join(lines)
        return ToolResult(success=True, output=output)

    except Exception as e:
        return ToolResult(success=False, error=str(e))


search_web_tool = Tool(
    name="search_web",
    description="使用 DuckDuckGo 搜索引擎查询信息。当用户问'查一下''搜索''最新情况'等开放问题时使用。",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词，例如 'Python 教程'"
            },
            "max_results": {
                "type": "integer",
                "description": "返回的搜索结果数量，默认 5 条",
                "default": 5
            }
        },
        "required": ["query"]
    },
    function=search_web_impl
)

SKILL_TOOLS = [search_web_tool]