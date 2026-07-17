# main.py
import yaml
from agent.cli import CLI
from agent.memory import Memory
from agent.llm.openai_provider import OpenAICompatibleProvider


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

        # 把用户输入加入记忆
        memory.add_user(user_input)

        # 构建消息（系统提示 + 历史对话）
        messages = [
            {"role": "system", "content": "你是一个 helpful 的 AI 助手。"}
        ] + memory.get_messages()

        # 调用 LLM
        response = llm.chat(messages)

        # 显示回复
        cli.display(response.content)

        # 把回复加入记忆
        memory.add_assistant(response.content)


if __name__ == "__main__":
    main()