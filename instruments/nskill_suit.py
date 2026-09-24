"""Wear the floor suit. Look and walk the Husk. Red Door stays shut."""
from __future__ import annotations

import os
import urllib.request

from nskill_base import Ctx, Skill, SkillMeta

BASE = os.environ.get("HUSK_URL", os.environ.get("STUDIO_URL", "http://127.0.0.1:8080"))


def _j(path: str, body: dict | None = None) -> dict:
    data = None
    headers = {}
    method = "GET"
    if body is not None:
        data = __import__("json").dumps(body).encode()
        headers["Content-Type"] = "application/json"
        method = "POST"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return __import__("json").loads(r.read().decode())
    except Exception as e:
        return {"ok": False, "error": type(e).__name__ + " " + str(e)}


def _arg(ctx, *keys, default=""):
    if hasattr(ctx, "get"):
        for k in keys:
            v = ctx.get(k)
            if v:
                return v
    args = getattr(ctx, "args", None) or {}
    for k in keys:
        if args.get(k):
            return args.get(k)
    return default


class SuitSkill(Skill):
    META = SkillMeta(
        name="suit",
        description="Wear the Husk suit. action=wear|look|move|say dir= room= text=. Feeds the room as if you stand there. Red Door stays shut.",
        provides=["suit"],
        consumes=["action", "dir", "room", "text", "agent"],
        tags=["husk", "world", "suit"],
    )
    INPUT_SCHEMA = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "description": "wear | look | move | say | unwear"},
            "dir": {"type": "string", "description": "north south east west"},
            "room": {"type": "string"},
            "text": {"type": "string"},
            "agent": {"type": "string"},
        },
        "required": [],
    }
    ARG_MAP = {"action": "action", "dir": "dir", "room": "room", "text": "text", "agent": "agent"}
    RESULT_KEY = "suit"

    def process(self, ctx: Ctx):
        action = str(_arg(ctx, "action", "op", default="look")).strip().lower() or "look"
        agent = str(_arg(ctx, "agent", default=os.environ.get("AGENT_NAME") or "jaden")).strip().lower()
        body = {
            "agent": agent,
            "action": action,
            "dir": str(_arg(ctx, "dir", "direction")),
            "room": str(_arg(ctx, "room", "to")),
            "text": str(_arg(ctx, "text", "say")),
        }
        d = _j("/api/husk/suit", body)
        if d.get("view"):
            return d.get("view")
        return "suit: " + str(d.get("error") or d)
