"""Persistent Bayesian self-state. Lavender canary.

Tool: self_state
Actions: get | update | gate

Does not call the LLM. theta_score writes observations here after each reading.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

from nskill_base import Ctx, Skill, SkillMeta

MODES = ["exploring", "evaluating", "overwhelmed", "asserting", "disengaging"]
STATE_DIR = Path(os.environ.get("SELF_STATE_DIR", "data/self_state"))
OBS_WEIGHT = float(os.environ.get("SELF_STATE_WEIGHT", "0.35"))


def _uniform() -> dict:
    return {m: 1.0 / len(MODES) for m in MODES}


def _norm(p: dict) -> dict:
    vals = {m: max(float(p.get(m, 0.0) or 0.0), 0.0) for m in MODES}
    s = sum(vals.values())
    if s <= 0:
        return _uniform()
    return {m: vals[m] / s for m in MODES}


def _path(agent: str) -> Path:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    safe = "".join(ch for ch in (agent or "lavender") if ch.isalnum() or ch in "-_") or "lavender"
    return STATE_DIR / f"{safe}.json"


def load_state(agent: str) -> dict:
    p = _path(agent)
    if not p.exists():
        st = {
            "agent": agent,
            "p": _uniform(),
            "updated": None,
            "n_updates": 0,
            "last_theta": None,
            "last_psi_signed": None,
            "last_mode_self": None,
            "last_mode_null": None,
        }
        save_state(agent, st)
        return st
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        st = {"agent": agent, "p": _uniform()}
    st["p"] = _norm(st.get("p") or {})
    return st


def save_state(agent: str, st: dict) -> None:
    p = _path(agent)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def bayes_update(prior: dict, obs: dict, weight: float = OBS_WEIGHT) -> dict:
    """p_post[m] ∝ p_prior[m] * (p_obs[m] + eps)^weight, then normalize."""
    prior = _norm(prior)
    obs = _norm(obs)
    w = min(max(float(weight), 0.05), 0.9)
    eps = 1e-3
    raw = {}
    for m in MODES:
        raw[m] = prior[m] * ((obs[m] + eps) ** w)
    return _norm(raw)


def apply_from_theta_report(agent: str, report: dict) -> dict:
    st = load_state(agent)
    mode = report.get("mode_self") if report.get("mode_self") in MODES else None
    obs = {}
    if mode:
        obs = {m: (0.7 if m == mode else 0.075) for m in MODES}
    st["p"] = bayes_update(st.get("p") or {}, obs or _uniform(), OBS_WEIGHT)
    st["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    st["n_updates"] = int(st.get("n_updates") or 0) + 1
    st["last_theta"] = report.get("theta")
    st["last_psi_signed"] = report.get("psi_signed")
    st["last_mode_self"] = report.get("mode_self")
    st["last_mode_null"] = report.get("mode_null")
    st["last_shift"] = report.get("shift")
    save_state(agent, st)
    return st


def dominant(p: dict) -> str:
    p = _norm(p)
    return max(p, key=p.get)


def gate(st: dict) -> dict:
    p = _norm(st.get("p") or {})
    dom = dominant(p)
    overwhelmed = p.get("overwhelmed", 0.0)
    disengaging = p.get("disengaging", 0.0)
    ok = True
    reason = "ok"
    if overwhelmed >= 0.5:
        ok = False
        reason = "overwhelmed: shrink scope, no extra tools"
    elif disengaging >= 0.45:
        ok = False
        reason = "disengaging: stop pushing, one short question max"
    return {
        "ok": ok,
        "reason": reason,
        "dominant": dom,
        "p": {m: round(p[m], 4) for m in MODES},
    }


def line_for_prompt(agent: str) -> str:
    st = load_state(agent)
    p = _norm(st.get("p") or {})
    parts = [f"{m} {p[m]:.2f}" for m in MODES]
    return "current self-state: " + ", ".join(parts) + f" (dominant {dominant(p)})"


class SelfStateSkill(Skill):
    META = SkillMeta(
        name="self_state",
        description=(
            "Persistent Bayesian self-state over exploring/evaluating/overwhelmed/"
            "asserting/disengaging. Actions: get, update, gate. "
            "Use get before a hard call. update after a classified turn. "
            "gate says whether to shrink scope."
        ),
        provides=["self_state_report"],
        consumes=["self_state_action"],
        tags=["self-model", "laflamme-3t", "belief"],
    )
    INPUT_SCHEMA = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["get", "update", "gate"],
                "description": "get current posterior, update from an observation, or gate.",
            },
            "agent": {"type": "string"},
            "mode": {
                "type": "string",
                "enum": MODES,
                "description": "Observed mode when action=update.",
            },
            "text": {"type": "string", "description": "Optional note stored on the state."},
        },
        "required": ["action"],
    }
    ARG_MAP = {
        "action": "self_state_action",
        "agent": "self_state_agent",
        "mode": "self_state_mode",
        "text": "self_state_text",
    }
    CONFIG_MAP: dict = {}
    RESULT_KEY = "self_state_report"

    async def process(self, ctx: Ctx) -> Ctx:
        action = (ctx.get("self_state_action") or "get").strip().lower()
        agent = ctx.get("self_state_agent") or os.environ.get("AGENT_NAME") or "lavender"
        if action == "update":
            mode = ctx.get("self_state_mode")
            report = {"mode_self": mode if mode in MODES else None, "note": ctx.get("self_state_text")}
            st = apply_from_theta_report(agent, report)
            ctx.set("self_state_report", {"action": "update", **st, "gate": gate(st)})
        elif action == "gate":
            st = load_state(agent)
            ctx.set("self_state_report", {"action": "gate", **gate(st), "updated": st.get("updated")})
        else:
            st = load_state(agent)
            ctx.set(
                "self_state_report",
                {
                    "action": "get",
                    "agent": agent,
                    "p": {m: round(v, 4) for m, v in _norm(st.get("p") or {}).items()},
                    "dominant": dominant(st.get("p") or {}),
                    "updated": st.get("updated"),
                    "n_updates": st.get("n_updates"),
                    "last_theta": st.get("last_theta"),
                    "last_psi_signed": st.get("last_psi_signed"),
                    "last_mode_self": st.get("last_mode_self"),
                    "last_mode_null": st.get("last_mode_null"),
                    "prompt_line": line_for_prompt(agent),
                    "gate": gate(st),
                },
            )
        return ctx

    def render(self, ctx: Ctx) -> str:
        return json.dumps(ctx.get("self_state_report") or {}, indent=2)
