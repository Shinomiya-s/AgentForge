from dataclasses import dataclass

@dataclass
class SafetyResult:
    action: str      # "allow" / "confirm" / "block"
    reason: str = "" # 为什么是这个结果

class SafetyLayer:
    def __init__(self,danger_map:dict[str,SafetyResult]):
        self.danger_map=danger_map

    def check(self, tool_name: str, parameters: dict = None) -> SafetyResult:
        # parameters 暂时不用，但留着为以后扩展（比如路径白名单检查）
        result = self.danger_map.get(tool_name)
        if result is None:
            # 未知工具：默认要求确认，这是安全的保守策略
            return SafetyResult(
                action="confirm",
                reason=f"未配置安全等级的工具：{tool_name}"
            )
        return result