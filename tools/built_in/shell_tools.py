import subprocess
from tools.base import ToolResult, Tool


def execute_command_impl(command: str) -> ToolResult:
    # 1. 用 subprocess.run(["powershell", "-Command", command], ...)
    try:
        result=subprocess.run([
            "powershell", "-Command", command],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            return ToolResult(success=True, output=result.stdout)
        else:
            return ToolResult(success=False, error=result.stderr)
    except subprocess.TimeoutExpired:
        return ToolResult(success=False, error="命令执行超时（超过30秒）")
    except Exception as e:
        return ToolResult(success=False, error=str(e))

execute_command_tool = Tool(
    name="execute_command",
    description="执行 PowerShell 命令，可以运行系统命令、查看目录、查看网络状态等",
    parameters={
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "要执行的 PowerShell 命令"
            }
        },
        "required": ["command"]
    },
    function=execute_command_impl
)

def python_execute_impl(code: str) -> ToolResult:
    try:
        result = subprocess.run(
            ["python", "-c", code],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            return ToolResult(success=True, output=result.stdout)
        else:
            return ToolResult(success=False, error=result.stderr)
    except subprocess.TimeoutExpired:
        return ToolResult(success=False, error="Python 代码执行超时")
    except Exception as e:
        return ToolResult(success=False, error=str(e))

python_execute_tool = Tool(
    name="python_execute",
    description="执行 Python 代码，返回 stdout 输出。适合计算、数据处理、字符串操作等。",
    parameters={
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "要执行的 Python 代码"
            }
        },
        "required": ["code"]
    },
    function=python_execute_impl
)