class CLI:
    def show_welcome(self):
        """启动时打印欢迎语"""
        print(f"""========================================
  AgentDemo - 你的个人 AI Agent
========================================
输入 /exit 退出对话""")

    def get_input(self) -> str:
        """等待用户输入，返回输入的字符串"""
        try:
            return input(">>> ")
        except EOFError:
            return "/exit"


    def display(self, message: str):
        """显示 Agent 的回复"""
        print(f"\nAgent: {message}\n")

    def ask_confirm(self, message: str) -> bool:
        """Phase 3 才用到：高危操作确认，返回 True/False"""
        response = input(f"{message} [y/n]: ").strip().lower()
        return response == "y"