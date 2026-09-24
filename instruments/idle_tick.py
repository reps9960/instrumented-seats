"""Idle proposal tick. Public contract only. Not a want-generator."""
from __future__ import annotations
import json, os, time
from pathlib import Path
ROOT = Path(os.environ.get("SELF_STATE_DIR", "data/self_state"))
PROPOSALS = ROOT / "proposals.jsonl"
def note(agent: str, want: str, why: str = "", action: str = "note") -> dict:
    ROOT.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "agent": agent, "action": action, "want": want, "why": why}
    with PROPOSALS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec
def close(agent: str, want: str, receipt: Path) -> dict:
    if not receipt.exists():
        return note(agent, want, why="close blocked: no receipt (%s)" % receipt)
    return note(agent, want, why="receipt %s" % receipt, action="close")
