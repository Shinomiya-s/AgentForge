import requests
from bs4 import BeautifulSoup

from tools.base import Tool, ToolResult


def http_request_impl(
        url: str,
        method: str = "GET",
        headers: dict = None,
        body: str = None,
        max_length: int = 8000
) -> ToolResult:
    """
    发送 HTTP 请求，返回清理后的文本。

    实现步骤（按这个顺序写）：
    1. 用 requests.request(method=method, url=url, headers=headers, data=body, timeout=15)
       注意：requests 的 data 参数传字符串就行
    2. 用 try/except 捕获：
       - requests.exceptions.Timeout → 返回 ToolResult(success=False, error="请求超时")
       - requests.exceptions.ConnectionError → 返回 ToolResult(success=False, error="连接失败")
       - 其他异常 → 返回 ToolResult(success=False, error=str(e))
    3. 成功后，检查 response.status_code。如果不是 200，error 里带上状态码
    4. 获取 response.text
    5. 判断 Content-Type 是不是 text/html（response.headers.get("content-type", "")）
       - 如果是 HTML：用 BeautifulSoup 清理
       - 如果不是 HTML（比如 JSON）：直接保留原文
    6. 截断到 max_length 个字符
    7. 返回 ToolResult(success=True, output=清理后的文本)
    """
    try:
        response=requests.request(method=method, url=url, headers=headers, data=body, timeout=15)
    except requests.exceptions.Timeout:
        return ToolResult(success=False, error="请求超时")
    except requests.exceptions.ConnectionError:
        return ToolResult(success=False, error="连接失败")
    except Exception as e:
        return ToolResult(success=False, error=str(e))
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        return ToolResult(success=False, error=f"HTTP {response.status_code}")
    ws=response.text
    if "text/html" in response.headers.get("content-type", ""):
        soup = BeautifulSoup(ws, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        clean_text = soup.get_text(separator="\n", strip=True)
        lines = [line.strip() for line in clean_text.splitlines() if line.strip()]
        ws = "\n".join(lines)
    if len(ws) > max_length:
        ws = ws[:max_length] + "\n\n[内容已截断，超出 max_length 限制]"
    return ToolResult(success=True,output=ws)

http_request_tool = Tool(
    name="http_request",
    description="发送 HTTP 请求（GET/POST 等），返回网页正文或 API 响应。自动清理 HTML 标签。",
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "请求的目标 URL，例如 https://api.example.com/data"
            },
            "method": {
                "type": "string",
                "description": "HTTP 方法：GET、POST、PUT、DELETE 等，默认为 GET",
                "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"]
            },
            "headers": {
                "type": "object",
                "description": "可选的请求头字典，例如 {\"Authorization\": \"Bearer xxx\"}"
            },
            "body": {
                "type": "string",
                "description": "请求体内容，用于 POST/PUT 请求"
            },
            "max_length": {
                "type": "integer",
                "description": "返回内容的最大字符数，防止 token 过多，默认 8000"
            }
        },
        "required": ["url"]
    },
    function=http_request_impl
)