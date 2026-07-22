import json
import re
from dataclasses import dataclass, field

@dataclass
class Plan:
    steps: list[dict]  # 每一步的清单
    current_step: int = 0  # 当前执行到第几步
    results: list[str] = field(default_factory=list)  # 每步的结果

    @property
    def is_done(self) -> bool:
        return self.current_step >= len(self.steps)

    def next_step(self) -> dict | None:
        if self.is_done:
            return None
        step = self.steps[self.current_step]
        self.current_step += 1
        return step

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
        if self.memory.should_summarize():
            old_msgs = self.memory.get_messages_to_summarize()
            summary = self._generate_summary(old_msgs)
            self.memory.apply_summary(summary)
            self.cli.display_info(f"📝 已生成对话摘要，保留最近 {self.memory.summary_keep_recent} 条消息。")
        try:
            is_plan_mode = user_input.startswith("/plan ")

            if is_plan_mode:
                # 去掉 /plan 前缀
                actual_input = user_input[6:].strip()
                self.memory.add_user(actual_input)
                # 走 Planner 流程...
                plan = self._create_plan(actual_input)
                print(f"DEBUG plan steps: {plan.steps}")
                # 走 Planner 流程
                self.cli.display_info(f"📝 任务需要 {len(plan.steps)} 个步骤，开始执行...")
                results = self._execute_plan(plan)

                # 执行完后，让 LLM 生成总结回复
                summary_prompt = f"我已经完成了用户的请求，执行过程如下：\n\n"
                for i, (step, result) in enumerate(zip(plan.steps, results), 1):
                    summary_prompt += f"步骤 {i}: {step.get('reason', '')}\n结果: {result}\n\n"
                summary_prompt += "请根据以上结果，给用户一个清晰、完整的总结回复。"

                summary_messages = self._build_messages(for_plan_summary=True) + [
                    {"role": "user", "content": summary_prompt}
                ]

                response = self.llm.chat(summary_messages)
                self.memory.add_assistant(response.content)
                return response.content
            else:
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
                        self.cli.display_tool(f"🔧 正在调用工具: {tool_name}({params})")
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
        except Exception as e:
            # 把错误信息也加到 Memory 里（可选，让 LLM 知道刚才失败了）
            # 返回一个字符串，让 main.py 能正常显示
            self.memory.add_assistant(f"处理请求时发生错误：{e}")
            return f"处理请求时发生错误：{e}"

    def _build_messages(self, for_plan_summary: bool = False) -> list:
        if for_plan_summary:
            system_msg = {
                "role": "system",
                "content": "你是一个任务总结助手。请基于已知的执行结果，给用户一个清晰、完整的回复。"
            }
        else:
            system_msg = {
                "role": "system",
                "content": (
                    "你是 helpful 的 AI 助手。\n"
                    "**重要规则**：\n"
                    "- 读取文件必须调用 read_file 工具...\n"
                    "..."
                )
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
            self.cli.display_warning(f"[Summary Memory] 生成摘要失败: {e}")
            return ""

    def _create_plan(self, user_input: str) -> Plan:
        tool_info = []
        for name, tool in self.registry.tools.items():
            params = list(tool.parameters.get("properties", {}).keys())
            tool_info.append(f"- {name}: 参数为 {params}")

        tools_text = "\n".join(tool_info)

        plan_messages = [
            {
                "role": "system",
                # ← 这里必须是 f-string！
                "content": f"""你是任务规划助手。

    可用工具及其正确参数名如下：
    {tools_text}

    规则：
    - 简单任务返回：[{{"step": 1, "action": "direct_reply", "reason": "简单任务"}}]
    - 复杂任务拆解成步骤，params 中的参数名必须与上面完全一致：

    示例：
    [
      {{"step": 1, "action": "list_files", "params": {{"directory": "."}}, "reason": "查看目录"}},
      {{"step": 2, "action": "read_file", "params": {{"file_path": "xxx"}}, "reason": "读取文件"}}
    ]

    注意：如无法确定参数值，params 可以留空，但参数名绝对不能用错。
    """
            },
            {"role": "user", "content": user_input}
        ]

        response = self.llm.chat(plan_messages)
        steps = parse_llm_json(response.content)

        if not steps or not isinstance(steps, list):
            # 解析失败，保守起见：认为是简单任务
            return Plan(steps=[{"step": 1, "action": "direct_reply", "reason": "解析失败，按简单任务处理"}])

        return Plan(steps=steps)

    def _execute_plan(self, plan: Plan) -> list[str]:
        results = []
        while not plan.is_done:
            step = plan.next_step()
            action = step.get("action")
            params = step.get("params", {})
            reason = step.get("reason", "")

            self.cli.display_tool(f"步骤 {plan.current_step}/{len(plan.steps)}: {reason}")

            # 安全检查（新增）
            safety_result = self.safety.check(action, params)

            if safety_result.action == "block":
                output = f"操作被安全层阻止：{safety_result.reason}"
                self.cli.display_warning(output)
            elif safety_result.action == "confirm":
                confirm_msg = f"⚠️ 危险操作：{action}({params})，{safety_result.reason}，是否继续？"
                if self.cli.ask_confirm(confirm_msg):
                    result = self.registry.execute(action, params)
                    output = result.output if result.success else f"失败: {result.error}"
                else:
                    output = "用户拒绝执行此操作"
            else:  # "allow"
                result = self.registry.execute(action, params)
                output = result.output if result.success else f"失败: {result.error}"

            results.append(output)
            self.memory.add_assistant(f"执行步骤：{reason}，结果：{output}")

        return results

def parse_llm_json(text: str) -> list | dict | None:
    """
    从 LLM 的回复中提取 JSON。
    支持 markdown 代码块包裹，解析失败返回 None。
    """
    if not text:
        return None

    # 1. 尝试直接解析（LLM 有时直接返回裸 JSON）
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. 尝试从 markdown 代码块中提取
    # 匹配 ```json ... ``` 或 ``` ... ```
    patterns = [
        r'```json\s*(.*?)\s*```',  # ```json ... ```
        r'```\s*(.*?)\s*```',       # ``` ... ```
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                continue

    # 3. 都失败了
    return None