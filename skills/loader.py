import importlib
import json
import os

from skills.base import Skill
from tools.registry import ToolRegistry


class SkillLoader:
    def __init__(self, skills_path: str, registry: ToolRegistry):
        self.skills_path = skills_path
        self.registry = registry
        # 记录已加载的技能，方便 /uninstall
        self.loaded_skills: dict[str, Skill] = {}

    def load_all(self) -> list[Skill]:
        loaded = []
        # 1. 遍历 skills_path 下的所有条目
        for entry in os.listdir(self.skills_path):
            skill_dir = os.path.join(self.skills_path, entry)

            # 2. 跳过不是目录的（比如文件），跳过 __pycache__
            if not os.path.isdir(skill_dir) or entry == "__pycache__":
                continue

            skill_json_path = os.path.join(skill_dir, "skill.json")
            # 没有 skill.json 的目录直接跳过
            if not os.path.exists(skill_json_path):
                continue

            # 打开并读取 JSON
            with open(skill_json_path, "r", encoding="utf-8") as f:
                manifest_dict = json.load(f)

            print(f"发现技能: {manifest_dict['name']}, 声明工具: {manifest_dict['tools']}")
            # 5. 动态导入这个目录下的 tools.py
            #    用 importlib.util.spec_from_file_location(...)
            #    用 module_from_spec(...)
            #    用 spec.loader.exec_module(...)
            tools_py_path = os.path.join(skill_dir, "tools.py")
            spec = importlib.util.spec_from_file_location(f"{entry}.tools", tools_py_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            # 6. 从 module 里读 SKILL_TOOLS 列表
            #    用 getattr(module, "SKILL_TOOLS", [])
            skill_tools = getattr(module, "SKILL_TOOLS", [])
            # 如果 SKILL_TOOLS 为空，给个提示
            if not skill_tools:
                print(f"警告：{entry} 的 SKILL_TOOLS 为空")
            # 7. 对每个 tool，调用 self.registry.register(tool)
            for tool in skill_tools:
                self.registry.register(tool)

            # 8. 创建一个 Skill 对象，加入 loaded 列表
            skill = Skill(
                name=manifest_dict["name"],
                description=manifest_dict["description"],
                version=manifest_dict["version"],
                tools=skill_tools,
                config=manifest_dict.get("config", {})
            )
            self.loaded_skills[skill.name] = skill
            loaded.append(skill)
        return loaded


# TODO: MCP (Model Context Protocol) 兼容
# 未来可以支持 skills/<name>/mcp.json 配置，
# 通过 subprocess 启动 MCP Server，然后通过 stdio/HTTP 通信，
# 把 Server 暴露的工具代理注册到 ToolRegistry。