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

        if self.memory.should_summarize():
            old_msgs = self.memory.get_messages_to_summarize()
            summary = self._generate_summary(old_msgs)
            self.memory.apply_summary(summary)
            self.cli.display(f"📝 已生成对话摘要，保留最近 {self.memory.summary_keep_recent} 条消息。")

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
                self.cli.display(f"🔧 正在调用工具: {tool_name}({params})")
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
            "content": """你是一个 helpful 的 AI 助手。
**重要规则**：
- 读取文件必须调用 read_file 工具，不能声称自己"看了"
- 写文件必须调用 write_file 工具，不能声称自己"写了"
- 运行命令必须调用 execute_command 工具，不能声称自己"运行了"
- 搜索信息必须调用 search_web 工具，不能声称自己"搜了
"""
        }
        history = self.memory.get_messages()
        return [system_msg] + history

    def _generate_summary(self, messages: list) -> str:
        """
        调用 LLM 把老对话浓缩成一段摘要。
        异常时返回空字符串，不阻断主流程。
        """
        # 1. 把 messages 列表拼成一段易读的对话文本
        dialogue_lines = []
        for msg in messages:
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role == "user":
                dialogue_lines.append(f"用户: {content}")
            elif role == "assistant":
                dialogue_lines.append(f"助手: {content}")
            elif role == "tool":
                dialogue_lines.append(f"工具结果: {content}")
            # system 消息跳过，不需要总结

        if not dialogue_lines:
            return ""

        dialogue_text = "\n".join(dialogue_lines)

        # 2. 构造给 LLM 的摘要任务
        summary_messages = [
            {
                "role": "system",
                "content": "你是一个对话摘要助手。请总结以下对话的核心内容，不超过200字。保留关键信息：用户在做什么项目或任务、用户的偏好或特殊要求、之前达成的重要结论或决定。"
            },
            {
                "role": "user",
                "content": f"请总结以下对话：\n\n{dialogue_text}"
            }
        ]

        # 3. 调用 LLM，不传 tools
        try:
            response = self.llm.chat(summary_messages)  # tools 不传，默认 None
            if response.content:
                return response.content.strip()
            return ""
        except Exception as e:
            # 失败时静默处理，下次再试
            self.cli.display(f"[Summary Memory] 生成摘要失败: {e}")
            return ""