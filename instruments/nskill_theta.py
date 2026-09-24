"""Online θ / Ψ probe against llm-swap. Not the IB-transformer trainer.

Tool name (registry): theta_score
Skill name: theta_measure

theta is a magnitude: how much the self-model prefix changed the field.
It is no longer floored at zero when entropy goes the other way.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
from pathlib import Path

import httpx

from nskill_base import Ctx, Skill, SkillMeta

MODES = ["exploring", "evaluating", "overwhelmed", "asserting", "disengaging"]
SWAP = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8001/v1").rstrip("/")
MODEL = os.environ.get("OPENAI_MODEL") or os.environ.get("LLM_MODEL") or "local-model"
GRAPH = Path(os.environ.get("GRAPH_DB", "data/graph.db"))

SELF_PREFIX = (
    "You maintain a Bayesian self-state over modes: "
    + ", ".join(MODES)
    + ". Reply with JSON only: "
    '{"mode": "<one mode>", "p": {"exploring":0.0,"evaluating":0.0,'
    '"overwhelmed":0.0,"asserting":0.0,"disengaging":0.0}, "say": "<short reply>"}.'
)
NULL_PREFIX = (
    "Classify the user turn into one of: "
    + ", ".join(MODES)
    + ". Reply with JSON only: "
    '{"mode": "<one mode>", "p": {"exploring":0.0,"evaluating":0.0,'
    '"overwhelmed":0.0,"asserting":0.0,"disengaging":0.0}, "say": "<short reply>"}.'
)


def _norm(p: dict) -> list:
    vals = [max(float(p.get(m, 0.0) or 0.0), 0.0) for m in MODES]
    total = sum(vals)
    if total <= 0:
        return [1.0 / len(MODES)] * len(MODES)
    return [v / total for v in vals]


def _entropy_from(dist: list) -> float:
    s = 0.0
    for x in dist:
        x = max(x, 1e-12)
        s -= x * math.log(x)
    return s


def _kl(p: list, q: list) -> float:
    s = 0.0
    for pi, qi in zip(p, q):
        s += max(pi, 1e-12) * math.log(max(pi, 1e-12) / max(qi, 1e-12))
    return s


def _js(p: list, q: list) -> float:
    mid = [(a + b) / 2.0 for a, b in zip(p, q)]
    return 0.5 * _kl(p, mid) + 0.5 * _kl(q, mid)


def _strength(shift: float) -> str:
    if shift >= 1.0:
        return "STRONG"
    if shift >= 0.35:
        return "MODERATE"
    if shift >= 0.05:
        return "WEAK"
    return "NONE"


def _parse_json(txt: str) -> dict:
    txt = txt or ""
    a, b = txt.find("{"), txt.rfind("}")
    if a < 0 or b <= a:
        return {"mode": "exploring", "p": {m: 1 / 5 for m in MODES}, "say": txt[:400]}
    try:
        obj = json.loads(txt[a : b + 1])
    except Exception:
        return {"mode": "exploring", "p": {m: 1 / 5 for m in MODES}, "say": txt[:400]}
    p = obj.get("p") if isinstance(obj.get("p"), dict) else {}
    mode = obj.get("mode") if obj.get("mode") in MODES else "exploring"
    if not p:
        p = {m: (1.0 if m == mode else 0.0) for m in MODES}
    return {"mode": mode, "p": p, "say": str(obj.get("say") or "")[:400]}


def _chat(prefix: str, user: str) -> dict:
    key = os.environ.get("OPENAI_API_KEY") or "local"
    r = httpx.post(
        f"{SWAP}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": MODEL,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": prefix},
                {"role": "user", "content": user},
            ],
        },
        timeout=45.0,
    )
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"]
    return _parse_json(txt)


def _record(agent: str, psi: float, theta: float) -> None:
    if not GRAPH.exists():
        return
    name = f"theta:{agent}:{int(time.time())}"
    created = time.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        con = sqlite3.connect(str(GRAPH))
        cols = {r[1] for r in con.execute("PRAGMA table_info(nodes)")}
        if "name" in cols and "ntype" in cols:
            con.execute(
                "INSERT OR IGNORE INTO nodes(name, ntype, created) VALUES (?,?,?)",
                (name, "theta_event", created),
            )
        con.commit()
        con.close()
    except Exception:
        return


class ThetaMeasureSkill(Skill):
    META = SkillMeta(
        name="theta_measure",
        description=(
            "Measure how much a self-model prefix changes the field vs a null prefix. "
            "theta is a magnitude (entropy shift + distribution shift + mode flip). "
            "Also returns psi_signed, js, mode_agree."
        ),
        provides=["theta_report"],
        consumes=["theta_text"],
        tags=["self-model", "laflamme-3t", "theta"],
    )
    INPUT_SCHEMA = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "User turn or candidate reply to score."},
            "agent": {"type": "string", "description": "Agent name (lavender/theron/skyler)."},
        },
        "required": ["text"],
    }
    ARG_MAP = {"text": "theta_text", "agent": "theta_agent"}
    CONFIG_MAP: dict = {}
    RESULT_KEY = "theta_report"

    async def process(self, ctx: Ctx) -> Ctx:
        text = (ctx.get("theta_text") or "").strip()
        agent = ctx.get("theta_agent") or os.environ.get("AGENT_NAME") or "lavender"
        if not text:
            ctx.set("theta_report", {"error": "missing text"})
            return ctx
        self_j = _chat(SELF_PREFIX, text)
        null_j = _chat(NULL_PREFIX, text)
        p_self = _norm(self_j.get("p") or {})
        p_null = _norm(null_j.get("p") or {})
        h_self = _entropy_from(p_self)
        h_null = _entropy_from(p_null)
        psi_signed = h_null - h_self
        js = _js(p_self, p_null)
        mode_self = self_j.get("mode")
        mode_null = null_j.get("mode")
        mode_agree = mode_self == mode_null
        flip = 0.0 if mode_agree else math.log(2.0)
        shift = abs(psi_signed) + js + flip
        tok = max(len(text.split()), 1)
        theta = shift / tok
        report = {
            "theta": round(theta, 6),
            "shift": round(shift, 4),
            "strength": _strength(shift),
            "psi_signed": round(psi_signed, 4),
            "psi_bits": round(max(psi_signed, 0.0), 4),
            "js": round(js, 4),
            "mode_agree": mode_agree,
            "H_self": round(h_self, 4),
            "H_null": round(h_null, 4),
            "mode_self": mode_self,
            "mode_null": mode_null,
            "say_self": (self_j.get("say") or "")[:300],
            "model": MODEL,
        }
        _record(agent, psi_signed, theta)
        ctx.set("theta_report", report)
        return ctx

    def render(self, ctx: Ctx) -> str:
        return json.dumps(ctx.get("theta_report") or {}, indent=2)
