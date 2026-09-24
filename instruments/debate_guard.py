"""Debate history, topic, evidence, and lore guards for coordinator.py."""
from __future__ import annotations

import difflib
import json
import re
import time
from pathlib import Path

LOG = Path(os.environ.get("SELF_STATE_DIR", "data/self_state")) / "debate_dispatch.jsonl"

FACTUAL_EXTRA = (
    "TOPIC MODE: factual. Do not use Husk, Spine, Wet Level, Cold Store, "
    "Red Door, Mesh, mittens, or Ghost-as-setting. Roles only. "
    "If a prior turn used lore on this factual topic, ignore it.\n"
)
FICTION_EXTRA = (
    "TOPIC MODE: fiction. Setting allowed. Every prior turn is tagged by "
    "speaker; do not treat another seat's line as yours.\n"
)
EVIDENCE_EXTRA = (
    "EVIDENCE RULE: any figure, standard number, catalogue count, case ID "
    "or exact date must carry a URL fetched this session via web_browse. "
    "If web_browse returned ERROR or WEB_BROWSE_UNAVAILABLE, write ESTIMATE: "
    "and do not invent a count or a standard. Do not ask the operator to "
    "enable the Browser tab inside debate prose.\n"
)
NUM_RE = re.compile(
    r"(\b(?:IEEE|IEC|ISO|NOAA|SWPC)\b[^\n]{0,40}\d|\b\d{4}\b|\b\d+\s+(?:years|storms|months|percent|%)\b)",
    re.I,
)


def split_topics(topic, extra=None):
    extra = extra or []
    found = [t.strip() for t in extra if t and str(t).strip()]
    if found:
        return found
    raw = (topic or "").strip()
    if not raw:
        return ["(untitled)"]
    parts = re.split(r"\s*(?:;|\n|\||\band then\b)\s*", raw, flags=re.I)
    parts = [p.strip(" -") for p in parts if p and len(p.strip()) > 3]
    return parts or [raw]


def block_for(turn_no, topics, max_turns):
    if not topics:
        return ""
    if len(topics) == 1:
        return topics[0]
    span = max(1, int(max_turns) // len(topics))
    idx = min((int(turn_no) - 1) // span, len(topics) - 1)
    return topics[idx]


def labeled_history(turns):
    lines = []
    for t in turns:
        who = t.get("speaker_name") or t.get("speaker") or "?"
        n = t.get("turn_no")
        body = (t.get("content") or "").strip().replace("\n", " ")[:500]
        lines.append("[turn %s | %s]: %s" % (n, who, body))
    return "\n".join(lines)


def assemble_prompt(turns, speaker_name, move_line, topic_block, mode):
    hist = labeled_history(turns)
    last = turns[-1] if turns else None
    head = (
        "You are %s. Prior turns are labelled by turn index and speaker. "
        "Do not copy another speaker. Do not continue their sentence as yours.\n"
        "This block subject: %s\nMode: %s.\n"
        % (speaker_name, topic_block, mode)
    )
    if hist:
        tag = "[turn %s | %s]" % (
            last.get("turn_no"),
            last.get("speaker_name") or last.get("speaker"),
        )
        head += "Transcript so far:\n" + hist + "\n"
        head += (
            "The immediately preceding turn is %s. "
            "Answer that turn, not an earlier one.\n" % tag
        )
    else:
        head += "No prior turns. Open on the assigned subject only.\n"
    head += "Instruction: " + move_line
    return head, [t.get("turn_no") for t in turns]


def assert_tail(turns):
    if not turns:
        return True, "empty"
    expected = max(t.get("turn_no") or 0 for t in turns)
    ok = turns[-1].get("turn_no") == expected
    return ok, "tail=%s max=%s" % (turns[-1].get("turn_no"), expected)


def similar_to_earlier(content, turns, threshold=0.6):
    body = (content or "").strip()
    if len(body) < 40 or not turns:
        return False, 0.0, -1
    best, idx = 0.0, -1
    for t in turns:
        other = (t.get("content") or "").strip()
        if len(other) < 40:
            continue
        r = difflib.SequenceMatcher(None, body, other).ratio()
        if r > best:
            best, idx = r, t.get("turn_no")
    return best > threshold, best, idx


def numeric_unsourced(content, fetch_count):
    if fetch_count and int(fetch_count) > 0:
        return False
    return bool(NUM_RE.search(content or ""))


def log_dispatch(did, speaker, turn_no, indices, topic_block, mode, extra=None):
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "debate_id": did,
        "speaker": speaker,
        "turn_no": turn_no,
        "history_indices": indices,
        "topic_block": topic_block,
        "mode": mode,
    }
    if extra:
        rec.update(extra)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
    except Exception:
        pass
