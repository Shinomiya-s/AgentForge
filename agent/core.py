import json


class AgentCore:
    def __init__(self, llm, memory, registry, cli):
        self.llm = llm
        self.memory = memory
        self.registry = registry
        self.cli = cli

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
                result = self.registry.execute(call["name"], call["arguments"])
                messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": result.output if result.success else result.error
                })


    def _build_messages(self) -> list:
        """
        构造发送给 LLM 的消息列表。
        格式：[系统提示] + [历史对话]
        """
        system_msg = {
            "role": "system",
            "content": "你是一个 helpful 的 AI 助手。当需要获取信息时，你可以使用可用的工具来完成任务。"
        }
        history = self.memory.get_messages()
        return [system_msg] + history