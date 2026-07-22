from colorama import init, Fore, Style

class CLI:
    def __init__(self, no_color=False):
        if not no_color:
            init()
        self.no_color = no_color

    def show_welcome(self):
        welcome = f"""{Fore.BLUE}========================================
      AgentDemo - 你的个人 AI Agent
========================================{Style.RESET_ALL}
输入 /exit 退出对话"""
        print(welcome)

    def get_input(self) -> str:
        """等待用户输入，返回输入的字符串"""
        try:
            return input(">>> ")
        except EOFError:
            return "/exit"


    def display(self, msg: str, color: str = None):
        """显示 Agent 的回复"""
        if color:
            color_code = getattr(Fore, color.upper(), "")
            print(color_code + f"\nAgent: {msg}" + Style.RESET_ALL)
        else:
            print(f"\nAgent: {msg}")

    def ask_confirm(self, message: str) -> bool:
        """Phase 3 才用到：高危操作确认，返回 True/False"""
        response = input(f"{message} [y/n]: ").strip().lower()
        return response == "y"

    def display_agent(self,msg:str):
        if not self.no_color:
            print(Fore.GREEN + f"Agent: {msg}" + Style.RESET_ALL)

    def display_tool(self,msg:str):
        if not self.no_color:
            print(Fore.CYAN + f"{msg}" + Style.RESET_ALL)

    def display_warning(self,msg:str):
        if not self.no_color:
            print(Fore.YELLOW + f"{msg}" + Style.RESET_ALL)

    def display_info(self,msg:str):
        print("[INFO] "+f"{msg}")