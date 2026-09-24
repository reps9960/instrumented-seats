"""Minimal skill base so these modules import off-box. Not the live catalogue."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
@dataclass
class SkillMeta:
    name: str
    description: str = ""
    tags: tuple = ()
@dataclass
class Ctx:
    agent: str = "jaden"
    extra: dict = field(default_factory=dict)
class Skill:
    meta: SkillMeta
    def run(self, ctx: Ctx, **kwargs) -> Any:
        raise NotImplementedError
