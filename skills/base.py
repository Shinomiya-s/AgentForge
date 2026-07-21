from dataclasses import dataclass

from tools.base import Tool

@dataclass
class Skill:
    name:str
    description:str
    version:str
    tools:list[Tool]
    config:dict[str,str]