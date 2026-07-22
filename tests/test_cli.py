from agent.cli import CLI

cli = CLI()
cli.show_welcome()

while True:
    user_input = cli.get_input()
    if user_input == "/exit":
        print("再见！")
        break
    cli.display_info(f"你说了：{user_input}")