from agent.memory import Memory

mem = Memory(max_turns=2)

mem.add_user("你好")
mem.add_assistant("你好！")
mem.add_user("今天几号")
mem.add_assistant("今天是7月17日")
mem.add_user("帮我写个Python函数")   # 超过 2 轮了

print(mem.get_messages())
# 应该只保留最近 2 轮（4条消息），最前面的"你好"那轮被删掉了