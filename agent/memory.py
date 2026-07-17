class Memory:
    def __init__(self,max_turns=10):
        self.max_turns=max_turns
        self.messages = []

    def add_user(self, content):
        """用户说了什么，记下来"""
        self.messages.append({"role":"user","content":content})
        self._trim()

    def add_assistant(self, content):
        """Agent 回复了什么，记下来"""
        self.messages.append({"role": "assistant", "content": content})
        self._trim()

    def get_messages(self):
        """把所有记下来的对话，按顺序返回给 LLM"""
        return self.messages.copy()

    def clear(self):
        """清空记忆（后面 CLI 加 /reset 命令时会用到）"""
        self.messages = []

    def _trim(self):
        """如果消息超过 max_turns 条，删除最老的"""
        # 注意：一轮对话 = user + assistant，所以 max_turns 是"轮数"
        # 列表长度限制应该是 max_turns * 2
        max_length = self.max_turns * 2
        while len(self.messages) > max_length:
            self.messages.pop(0)  # 删掉最前面的一条