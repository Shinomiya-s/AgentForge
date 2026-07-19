import os

from tools.base import ToolResult, Tool


def read_file_impl(file_path: str) -> ToolResult:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return ToolResult(success=True, output=content)
    except FileNotFoundError:
        return ToolResult(success=False, error=f"文件未找到: {file_path}")
    except Exception as e:
        return ToolResult(success=False, error=str(e))

def write_file_impl(file_path: str,content: str) -> ToolResult:
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return ToolResult(success=True, output="写入成功")
    except Exception as e:
        return ToolResult(success=False, error="出现异常：" + str(e))

def list_files_impl(directory: str = ".") -> ToolResult:
    try:
        files = os.listdir(directory)
        if not files:
            output = "（空目录）"
        else:
            output = "\n".join(sorted(files))  # sorted 让输出稳定，不乱序
        return ToolResult(success=True, output=output)
    except FileNotFoundError:
        return ToolResult(success=False, error=f"目录不存在: {directory}")
    except Exception as e:
        return ToolResult(success=False, error=str(e))


read_file_tool = Tool(
    name="read_file",
    description="读取本地文件的内容",
    parameters={
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "文件的绝对路径或相对路径"
            }
        },
        "required": ["file_path"]
    },
    function=read_file_impl
)

list_files_tool = Tool(
    name="list_files",
    description="列出指定目录下的文件和子目录",
    parameters={
        "type": "object",
        "properties": {
            "directory": {
                "type": "string",
                "description": "要列出的目录路径，默认为当前目录"
            }
        },
        "required": []
    },
    function=list_files_impl
)

write_file_tool = Tool(
    name="write_file",
    description="写入或覆盖本地文件",
    parameters={
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "文件的绝对路径或相对路径"
            },
            "content": {
                "type": "string",
                "description": "要写入的文件内容"
            }
        },
        "required": ["file_path", "content"]
    },
    function=write_file_impl
)