import json


class AgentCore:
    def __init__(self, llm, memory, registry, cli, safety):
        self.llm = llm
        self.memory = memory
        self.registry = registry
        self.cli = cli
        self.safety = safety

    def run_turn(self, user_input: str) -> str:
        """
        处理一个完整的用户输入回合。
        返回值：Agent 的最终回答（字符串）
        """
        # 把用户输入加入记忆
        self.memory.add_user(user_input)
        # 构建消息列表（系统提示 + 历史对话）
        messages = self._build_messages()

        # 获取所有工具的 OpenAI 格式描述
        tools = self.registry.get_all_tools()

        while True:
            # 第一次调用 LLM
            response = self.llm.chat(messages,tools)
            if not response.tool_calls:
                # LLM 直接回答，不需要工具，结束循环
                self.memory.add_assistant(response.content)
                return response.content
            # LLM 想要调用工具
            # 1. 追加 assistant 消息（含 tool_calls）
            messages.append({
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["arguments"])  # 转回字符串！
                        }
                    }
                    for call in response.tool_calls
                ]
            })
            # 遍历每个 tool_call，执行工具，构造 tool 消息追加到 messages
            for call in response.tool_calls:
                tool_name = call["name"]
                params = call["arguments"]

                # 1. 安全检查
                safety_result = self.safety.check(tool_name, params)

                if safety_result.action == "block":
                    # 直接拒绝，不执行
                    observation = f"操作被安全层阻止：{safety_result.reason}"

                elif safety_result.action == "confirm":
                    # 2. 高危操作 → 暂停问用户
                    confirm_msg = f"⚠️ 危险操作：{tool_name}({params})，{safety_result.reason}，是否继续？"
                    user_confirmed = self.cli.ask_confirm(confirm_msg)

                    if user_confirmed:
                        # 用户确认，执行
                        result = self.registry.execute(tool_name, params)
                        observation = result.output if result.success else result.error
                    else:
                        # 用户拒绝
                        observation = "用户拒绝执行此操作"

                else:  # "allow"
                    # 3. 安全操作，直接执行
                    result = self.registry.execute(tool_name, params)
                    observation = result.output if result.success else result.error

                messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": observation
                })


    def _build_messages(self) -> list:
        """
        构造发送给 LLM 的消息列表。
        格式：[系统提示] + [历史对话]
        """
        system_msg = {
            "role": "system",
            "content": "你是一个 helpful 的 AI 助手。当需要获取信息时，你可以使用可用的工具来完成任务。"
                       "**重要：不要声称执行了你没有实际调用的操作。如果你需要修改系统设置（如音量），必须调用 execute_command 工具，不能仅通过文本回复。**"
        }
        history = self.memory.get_messages()
        return [system_msg] + history