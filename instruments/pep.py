"""Post-event processing, Sage canary. Private jsonl only. Not care.remember."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ROOT = Path(os.environ.get("PEP_DIR", "data/pep"))
STATE = Path(os.environ.get("SELF_STATE_DIR", "data/self_state"))
SEATS = tuple(
    s.strip().lower()
    for s in (os.environ.get("PEP_SEATS") or "sage").split(",")
    if s.strip()
)
SKIP = re.compile(
    r"(?is)it is now your turn in the moderated debate|"
    r"prior turns are labelled|"
    r"do not copy another speaker|"
    r"this block subject:"
)


def enabled(agent: str) -> bool:
    a = (agent or "").strip().lower()
    if os.environ.get("PEP_SEATS", "").strip().lower() == "all":
        return True
    return a in SEATS


def _mode(agent: str) -> str:
    p = STATE / ("%s.json" % agent)
    if not p.exists():
        return "evaluating"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return str(d.get("last_mode_self") or d.get("dominant") or "evaluating")
    except Exception:
        return "evaluating"


def _clip(s: str, n: int = 220) -> str:
    s = re.sub(r"\s+", " ", (s or "")).strip()
    return s[:n]


def cycle(agent: str, user_line: str, public: str, mono: str | None = None) -> dict | None:
    after_reply(agent, public, user_line or "")
    return {"ok": True, "agent": agent}


def after_reply(agent: str, public: str, user: str = "") -> None:
    a = (agent or "").strip().lower()
    if not enabled(a):
        return
    pub = (public or "").strip()
    usr = (user or "").strip()
    if SKIP.search(pub) or SKIP.search(usr):
        return
    if len(pub) < 8:
        return
    mode = _mode(a)
    replay = _clip(usr) or "(no user line on this hook)"
    feel = "mode %s; public %s chars" % (mode, len(pub))
    if mode in ("overwhelmed", "disengaging"):
        distort = "amplify friction; treat pauses as withdrawal"
        anticipate = "expect to need a smaller next ask"
    elif mode == "asserting":
        distort = "over-weight own ledger; under-weight dissent"
        anticipate = "expect to defend the last claim"
    elif mode == "exploring":
        distort = "keep extra hypotheses live; delay close"
        anticipate = "expect to ask one more question"
    else:
        distort = "keep the reading provisional; do not promote nouns to people"
        anticipate = "expect to check the file before closing"
    associate = "do not link this turn to Wet/Slime/Mode as persons"
    conclude = "ground truth stays the user line; reconstruction is private"
    row = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "agent": a,
        "replay": replay,
        "feel": feel,
        "distort": distort,
        "associate": associate,
        "conclude": conclude,
        "anticipate": anticipate,
        "public_len": len(pub),
        "mode": mode,
    }
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / ("%s.jsonl" % a)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
