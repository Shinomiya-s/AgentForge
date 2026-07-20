class Memory:
    def __init__(self,max_turns=50,summary_threshold=0, summary_keep_recent=6):
        self.max_turns=max_turns
        self.summary_threshold=summary_threshold
        self.summary_keep_recent=summary_keep_recent
        self.summary = ""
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
        messages = self.messages.copy()
        if self.summary:
            # 把摘要作为第一条消息插入
            summary_msg = {"role": "system", "content": f"[对话摘要] {self.summary}"}
            messages.insert(0, summary_msg)
        return messages

    def clear(self):
        self.messages = []
        self.summary = ""

    def _trim(self):
        """如果消息超过 max_turns 条，删除最老的"""
        # 注意：一轮对话 = user + assistant，所以 max_turns 是"轮数"
        # 列表长度限制应该是 max_turns * 2
        max_length = self.max_turns * 2
        while len(self.messages) > max_length:
            self.messages.pop(0)  # 删掉最前面的一条

    def should_summarize(self) -> bool:
        # threshold 必须大于 keep_recent + 2，否则不触发
        effective_threshold = max(self.summary_threshold, self.summary_keep_recent + 2)
        if 0 < effective_threshold <= len(self.messages):
            return True
        return False

    def get_messages_to_summarize(self) -> list:
        # 返回最老的 (len(self.messages) - summary_keep_recent) 条消息
        # 比如 messages 有 20 条，keep_recent=6，就返回前 14 条
        cutoff = len(self.messages) - self.summary_keep_recent
        if cutoff <= 0:
            return []
        return self.messages[:cutoff]

    def apply_summary(self, summary_text: str):
        if not summary_text:
            return
        if self.summary:
            self.summary += "\n" + summary_text
        else:
            self.summary = summary_text
        self.messages = self.messages[-self.summary_keep_recent:]