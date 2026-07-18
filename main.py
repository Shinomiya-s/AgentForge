# main.py
import yaml
from agent.cli import CLI
from agent.memory import Memory
from agent.llm.openai_provider import OpenAICompatibleProvider
from tools.registry import ToolRegistry
from tools.built_in.file_tools import read_file_tool, list_files_tool
from agent.core import AgentCore

def load_config(path="config.yaml"):
    """读取配置文件"""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    # 1. 读配置
    config = load_config()
    llm_config = config["llm"]
    memory_config = config["memory"]

    # 2. 初始化三个核心模块
    cli = CLI()
    memory = Memory(max_turns=memory_config["max_turns"])
    llm = OpenAICompatibleProvider(
        api_key=llm_config["api_key"],
        model=llm_config["model"],
        base_url=llm_config.get("base_url"),
        max_tokens=llm_config.get("max_tokens", 2048)  # 新增
    )

    # 3. 显示欢迎语
    cli.show_welcome()

    # 初始化工具注册表
    registry = ToolRegistry()
    registry.register(read_file_tool)
    registry.register(list_files_tool)

    # 初始化 Agent Core（把 CLI 也传进去，Phase 3 做安全确认时会用到）
    core = AgentCore(llm, memory, registry, cli)

    # 4. 主循环
    while True:
        user_input = cli.get_input()

        # 处理命令
        if user_input == "/exit":
            cli.display("再见！")
            break

        if user_input == "/reset":
            memory.clear()
            cli.display("记忆已清空。")
            continue

        response = core.run_turn(user_input)
        cli.display(response)


if __name__ == "__main__":
    main()