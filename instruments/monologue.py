"""Private type-II line. Not user-visible. Not an entity. Sage canary first."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ROOT = Path(os.environ.get("SELF_STATE_DIR", "data/self_state")) / "monologue"
SEATS = tuple(
    s.strip().lower()
    for s in (os.environ.get("MONOLOGUE_SEATS") or "sage").split(",")
    if s.strip()
)
WRAP = re.compile(r"(?is)<mono>(.*?)</mono>")
MARK = re.compile(
    r"(?is)^\s*(?:THINK|MONO|INNER)\s*[:\-]\s*(.+?)(?:\n\s*\n|\n(?=SAY\s*[:\-])|$)"
)
SAY = re.compile(r"(?is)^\s*SAY\s*[:\-]\s*")


def enabled(agent: str) -> bool:
    a = (agent or "").strip().lower()
    if os.environ.get("MONOLOGUE_SEATS", "").strip().lower() == "all":
        return True
    return a in SEATS


def prompt_line(agent: str) -> str:
    if not enabled(agent):
        return ""
    return (
        "Before the spoken reply, write one private line: "
        "THINK: <mode and what you will not claim>. "
        "Then SAY: <the user-visible reply only>. "
        "Never put THINK text in SAY. THINK is not a person and not a memory entity."
    )


def split_public(text: str) -> tuple[str, str]:
    raw = text or ""
    w = WRAP.search(raw)
    if w:
        inner = w.group(1).strip()
        public = WRAP.sub("", raw).strip()
        public = SAY.sub("", public).strip()
        return public or raw.strip(), inner
    m = MARK.search(raw)
    inner = (m.group(1).strip() if m else "")
    public = MARK.sub("", raw, count=1)
    public = SAY.sub("", public).strip()
    if not public:
        public = raw.strip()
    return public, inner


def record(agent: str, inner: str, public: str) -> None:
    if not inner:
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "agent": (agent or "").strip().lower(),
        "think": inner[:500],
        "said_chars": len(public or ""),
    }
    path = ROOT / ("%s.jsonl" % row["agent"])
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def apply_reply(agent: str, text: str) -> str:
    if not enabled(agent):
        return text
    public, inner = split_public(text)
    try:
        record(agent, inner, public)
    except Exception:
        pass
    return public
