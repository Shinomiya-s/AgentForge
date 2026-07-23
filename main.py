# main.py
import yaml

from agent.cli import CLI
from agent.core import AgentCore
from agent.llm.openai_provider import OpenAICompatibleProvider
from agent.memory import Memory
from agent.safety import SafetyLayer, SafetyResult
from skills.loader import SkillLoader
from tools.built_in import BUILT_IN_TOOLS
from tools.registry import ToolRegistry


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
    memory = Memory(
        max_turns=memory_config["max_turns"],
        summary_threshold=memory_config.get("summary_threshold", 0),
        summary_keep_recent=memory_config.get("summary_keep_recent", 6)
    )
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
    for tool in BUILT_IN_TOOLS:
        registry.register(tool)
    loader = SkillLoader("skills", registry)
    loaded = loader.load_all()
    cli.display_info(f"共加载 {len(loaded)} 个技能")
    safety_config = config.get("safety", {})
    level_map = safety_config.get("levels", {})

    # 字符串 → SafetyResult 的转换函数
    def parse_level(tool_name: str, level: str) -> SafetyResult:
        if level == "safe":
            return SafetyResult(action="allow")
        elif level == "dangerous":
            return SafetyResult(action="confirm", reason=f"工具 '{tool_name}' 被标记为高危操作")
        elif level == "medium":
            return SafetyResult(action="allow")
        else:
            # 未知等级，保守策略：要求确认
            return SafetyResult(action="confirm", reason=f"工具 '{tool_name}' 安全等级未知")

    # 把 config 里的字符串全转成 SafetyResult
    danger_map = {
        name: parse_level(name, level)
        for name, level in level_map.items()
    }

    safety = SafetyLayer(danger_map)

    # 初始化 Agent Core（把 CLI 也传进去，Phase 3 做安全确认时会用到）
    core = AgentCore(llm, memory, registry, cli,safety)

    # 4. 主循环
    while True:
        user_input = cli.get_input()

        # 处理命令
        if user_input == "/exit":
            cli.display_info("再见！")
            break

        if user_input == "/reset":
            memory.clear()
            cli.display_info("记忆已清空。")
            continue

        if user_input == "/tools":
            tools = registry.get_all_tools()
            for tool in tools:
                print(f"- {tool['function']['name']}: {tool['function']['description']}")
            continue

        if core.memory.should_summarize():
            old_msgs = core.memory.get_messages_to_summarize()
            summary = core._generate_summary(old_msgs)
            core.memory.apply_summary(summary)

        try:
            response = core.run_turn(user_input)
            cli.display_agent(response)
        except Exception as e:
            cli.display_warning(f"系统错误：{e}")


if __name__ == "__main__":
    main()