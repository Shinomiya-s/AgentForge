import json
import re
from dataclasses import dataclass, field

@dataclass
class Plan:
    steps: list[str]  # ✅ 步骤描述字符串
    current_step: int = 0
    execution_history: list[dict] = field(default_factory=list)  # ✅ 别忘了这个！

    @property
    def is_done(self) -> bool:
        return self.current_step >= len(self.steps)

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
        try:
            is_plan_mode = user_input.startswith("/plan ")

            if is_plan_mode:
                actual_input = user_input[6:].strip()
                self.memory.add_user(actual_input)

                plan = self._create_plan(actual_input)
                self.cli.display_info(f"📋 计划生成，共 {len(plan.steps)} 步")

                # 直接执行并返回总结
                return self._execute_plan(plan, actual_input)
            else:
                # 把用户输入加入记忆
                self.memory.add_user(user_input)
                # 构建消息列表（系统提示 + 历史对话）
                messages = self._build_messages()

                # 获取所有工具的 OpenAI 格式描述
                tools = self.registry.get_all_tools()
                max_tool_calls = 5  # ✅ 最多试 5 次工具
                tool_call_count = 0
                while tool_call_count < max_tool_calls:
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
                                observation = result.output or result.error or "（工具无输出）"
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
                        tool_call_count += 1
                messages.append({
                    "role": "user",
                    "content": "工具调用次数已达上限。请立即根据已获得的工具结果给出最终答案，不要再调用任何工具。"
                })
                summary_response = self.llm.chat(messages)
                final_message = summary_response.content or "（工具已用尽，未能生成答案）"
                self.memory.add_assistant(final_message)
            return final_message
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
        plan_messages = [
            {
                "role": "system",
                "content": """你是任务规划助手。

    请把用户的请求拆分成 3-8 个高层步骤，只返回一个 JSON 字符串数组。

    规则：
    - 不要写具体的工具调用名
    - 不要写参数名
    - 只用自然语言描述"做什么"
    - 直接返回数组，不要 markdown，不要解释

    例子：
    ["查看当前目录结构", "找到目标文件", "读取文件内容", "根据内容生成新文件"]
    """
            },
            {"role": "user", "content": user_input}
        ]

        response = self.llm.chat(plan_messages)
        steps = parse_llm_json(response.content)

        # 容错处理
        if not steps or not isinstance(steps, list):
            # 解析失败，退化成一步计划
            steps = [user_input]
        # 容错处理...
        return Plan(steps=steps)

    def _execute_plan(self, plan: Plan, original_goal: str) -> str:
        while not plan.is_done:
            step_description = plan.steps[plan.current_step]
            # 构造这一步的 prompt（不带 /plan）
            step_prompt = self._build_step_prompt(plan, step_description, original_goal)
            # 直接调用 run_turn！它会自动走普通 ReAct 模式
            step_result = self._react_without_memory(step_prompt)

            # 检查是否要提前结束（放宽一点，不强制在绝对第一行）
            is_finished = "[FINISHED]" in step_result

            if is_finished:
                # 把标记去掉，只保留真正的内容
                step_result = step_result.replace("[FINISHED]", "").strip()
                self.cli.display_info("✅ 任务已提前完成")

            # 然后再记录
            plan.execution_history.append({
                "step": plan.current_step + 1,
                "description": step_description,
                "result": step_result
            })

            if is_finished:
                break
            self.cli.display_info(f"✅ 第 {plan.current_step + 1}/{len(plan.steps)} 步完成")
            plan.current_step += 1
        # 最后生成总结
        return self._generate_final_summary(plan, original_goal)

    def _build_step_prompt(self, plan: Plan, step_description: str, original_goal: str) -> str:
        # 1. 格式化完整计划（给 LLM 大局观）
        plan_lines = []
        for i, step in enumerate(plan.steps, 1):
            if i == plan.current_step + 1:
                plan_lines.append(f"{i}. {step}  ← 当前步骤")
            else:
                plan_lines.append(f"{i}. {step}")
        plan_text = "\n".join(plan_lines)

        # 2. 格式化之前的执行历史
        history_lines = []
        recent_history = plan.execution_history[-2:]  # ✅ 只留最后 2 步
        for record in recent_history:
            history_lines.append(f"第 {record['step']} 步：{record['description']}")
            history_lines.append(f"结果：{record['result']}")
            history_lines.append("")
        history_text = "\n".join(history_lines) if history_lines else "（还没有执行任何步骤）"
        # 3. 组装成完整的 prompt
        prompt = f"""
    我们正在执行一个计划。

    最终目标：{original_goal}

    完整计划：
    {plan_text}

    之前步骤的执行结果：
    {history_text}

    现在请执行第 {plan.current_step + 1} 步：{step_description}
    
最后，如果你认为整个计划的所有目标都已经完成了，不需要继续后面的步骤了，
就在回答的第一行单独写 [FINISHED]，然后再写你的执行结果。
如果还有步骤要执行，就不要写这个标记。
    """

        return prompt.strip()

    def _generate_final_summary(self, plan: Plan, original_goal: str) -> str:
        # 1. 把执行历史整理成文本
        history_lines = []
        for record in plan.execution_history:
            history_lines.append(f"第 {record['step']} 步：{record['description']}")
            history_lines.append(f"结果：{record['result']}")
            history_lines.append("")
        history_text = "\n".join(history_lines)

        # 2. 构造给 LLM 的总结 prompt
        summary_messages = [
            {
                "role": "system",
                "content": """你是任务总结助手。请根据执行历史，给用户一个清晰、自然的最终总结。

    总结要包含：
    1. 我们完成了什么目标
    2. 一共执行了几步
    3. 关键的执行结果（不用太细，挑重要的说）
    4. 最终结论/交付的东西

    语气友好，像人说话一样，不要太机械。"""
            },
            {
                "role": "user",
                "content": f"""
    原始目标：{original_goal}

    执行历史：
    {history_text}

    请给出最终总结。
    """
            }
        ]

        # 3. 调用 LLM（不用传 tools，因为只是总结）
        try:
            response = self.llm.chat(summary_messages)
            return response.content
        except Exception as e:
            # LLM 挂了就 fallback 到简单总结
            return f"任务完成，共执行 {len(plan.steps)} 步。"

    def _review_step(self, plan: Plan, original_goal: str) -> str:
        # 简化版：只检查是不是已经干完了，不做重规划
        review_prompt = f"""
    我们正在执行计划。
    目标：{original_goal}
    已经执行了 {plan.current_step + 1} 步，结果是：
    {self._format_execution_history(plan.execution_history)}

    还剩 {len(plan.steps) - plan.current_step - 1} 步没做。

    请问：我们是不是其实已经完成全部目标了？
    - 如果全干完了，返回：finish_early
    - 如果还有事没干，返回：ok

    只返回这两个词其中一个，不要别的。
    """

        messages = [{"role": "user", "content": review_prompt}]
        response = self.llm.chat(messages)
        result = response.content.strip().lower()

        if "finish" in result or "early" in result:
            return "finish_early"
        return "ok"

    def _format_execution_history(self, history: list[dict]) -> str:
        """把执行历史列表格式化成可读的文本"""
        if not history:
            return "（还没有执行任何步骤）"

        lines = []
        for record in history:
            lines.append(f"第 {record['step']} 步：{record['description']}")
            lines.append(f"结果：{record['result']}")
            lines.append("")

        return "\n".join(lines)

    def _replan_remaining_steps(self, plan: Plan, original_goal: str):
        """重新规划剩下的步骤"""

        replan_prompt = f"""
    我们执行计划到一半，发现需要调整。

    目标：{original_goal}
    已经完成：{plan.current_step} 步
    执行历史：
    {self._format_execution_history(plan.execution_history)}

    请重新规划剩下的步骤，还是返回 JSON 字符串数组，只包含剩下要做的事。
    不要包含已经做完的步骤。
    """

        # ✅ 先调用 LLM！
        messages = [{"role": "user", "content": replan_prompt}]
        response = self.llm.chat(messages)

        new_steps = parse_llm_json(response.content)

        # ✅ 容错：如果解析失败，就不修改原计划
        if not new_steps or not isinstance(new_steps, list):
            self.cli.display_warning("重规划失败，按原计划继续")
            return

        # 替换 plan.steps 里剩下的部分
        plan.steps = plan.steps[:plan.current_step] + new_steps

    def _react_without_memory(self, user_input: str) -> str:
        messages = self._build_messages()
        messages.append({"role": "user", "content": user_input})

        tools = self.registry.get_all_tools()
        tool_call_count = 0

        while tool_call_count < 5:
            response = self.llm.chat(messages, tools)
            if not response.tool_calls:
                return response.content

            # 1. 加 assistant 消息（带 tool_calls）
            messages.append({
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["arguments"])
                        }
                    }
                    for call in response.tool_calls
                ]
            })

            # 2. 执行每个工具，加 tool 消息
            for call in response.tool_calls:
                tool_name = call["name"]
                params = call["arguments"]
                self.cli.display_tool(f"🔧 正在调用工具: {tool_name}({params})")

                # 安全检查
                safety_result = self.safety.check(tool_name, params)

                if safety_result.action == "block":
                    observation = f"操作被安全层阻止：{safety_result.reason}"
                elif safety_result.action == "confirm":
                    confirm_msg = f"⚠️ 危险操作：{tool_name}({params})，{safety_result.reason}，是否继续？"
                    if self.cli.ask_confirm(confirm_msg):
                        result = self.registry.execute(tool_name, params)
                        observation = result.output if result.success else result.error
                    else:
                        observation = "用户拒绝执行此操作"
                else:  # allow
                    result = self.registry.execute(tool_name, params)
                    observation = result.output if result.success else result.error

                # 加到本地 messages，不污染全局 memory
                messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": observation
                })

            tool_call_count += 1

        return "试了好几次都没搞定，放弃了"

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