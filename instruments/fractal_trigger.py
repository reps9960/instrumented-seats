"""Fractal load from the 5-mode posterior. Gates THINK. Not a consciousness claim."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

STATE = Path(os.environ.get("PLATFORM_ROOT", ".")) / "self_state"
MAX_ITER = 64
# Edge of the set: neither instant escape nor deep interior.
TRIG_LO = 16
TRIG_HI = 48


def _p(agent: str) -> dict:
    path = STATE / ("%s.json" % (agent or "").strip().lower())
    if not path.exists():
        return {
            "exploring": 0.2,
            "evaluating": 0.2,
            "overwhelmed": 0.2,
            "asserting": 0.2,
            "disengaging": 0.2,
        }
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        p = d.get("p") or {}
        return {k: float(p.get(k, 0.2)) for k in (
            "exploring", "evaluating", "overwhelmed", "asserting", "disengaging"
        )}
    except Exception:
        return {
            "exploring": 0.2,
            "evaluating": 0.2,
            "overwhelmed": 0.2,
            "asserting": 0.2,
            "disengaging": 0.2,
        }


def seed_c(p: dict) -> complex:
    re = float(p.get("asserting", 0.2)) - float(p.get("evaluating", 0.2))
    im = float(p.get("exploring", 0.2)) - float(p.get("disengaging", 0.2))
    # map into the main cardioid neighbourhood
    return complex(re * 0.85 - 0.55, im * 0.75)


def escape_iter(c: complex, max_iter: int = MAX_ITER) -> int:
    z = 0j
    for n in range(max_iter):
        z = z * z + c
        if (z.real * z.real + z.imag * z.imag) > 4.0:
            return n
    return max_iter


def higuchi(xs: list[float], kmax: int = 6) -> float | None:
    n = len(xs)
    if n < 8:
        return None
    lk = []
    ks = []
    for k in range(1, min(kmax, n // 2) + 1):
        acc = 0.0
        mmax = 0
        for m in range(k):
            idx = list(range(m, n, k))
            if len(idx) < 2:
                continue
            length = sum(abs(xs[idx[i]] - xs[idx[i - 1]]) for i in range(1, len(idx)))
            length *= (n - 1) / (k * k * (len(idx) - 1))
            acc += length
            mmax += 1
        if mmax:
            lk.append(math.log(acc / mmax + 1e-12))
            ks.append(math.log(1.0 / k))
    if len(lk) < 2:
        return None
    xbar = sum(ks) / len(ks)
    ybar = sum(lk) / len(lk)
    num = sum((ks[i] - xbar) * (lk[i] - ybar) for i in range(len(ks)))
    den = sum((ks[i] - xbar) ** 2 for i in range(len(ks)))
    if den == 0:
        return None
    return round(num / den, 4)


def measure(agent: str) -> dict:
    p = _p(agent)
    c = seed_c(p)
    n = escape_iter(c)
    phi = round(n / float(MAX_ITER), 4)
    on = TRIG_LO <= n <= TRIG_HI
    fd = None
    pep = STATE / "pep" / ("%s.jsonl" % (agent or "").strip().lower())
    if pep.exists():
        lens = []
        for line in pep.read_text(encoding="utf-8", errors="replace").splitlines()[-24:]:
            try:
                rec = json.loads(line)
                lens.append(float(len(rec.get("replay") or "")))
            except Exception:
                continue
        fd = higuchi(lens)
    return {
        "agent": (agent or "").strip().lower(),
        "c_re": round(c.real, 4),
        "c_im": round(c.imag, 4),
        "iter": n,
        "phi": phi,
        "trigger": on,
        "fd": fd,
        "p": p,
    }


def prompt_line(agent: str) -> str:
    m = measure(agent)
    fd = m.get("fd")
    fd_s = (" fd=%.3f" % fd) if isinstance(fd, float) else ""
    state = "ON" if m["trigger"] else "OFF"
    if m["trigger"]:
        rule = "Trigger ON: write THINK first (one line), then SAY. Do not quote THINK."
    else:
        rule = "Trigger OFF: one short SAY only. No extra scene-setting."
    return (
        "FRACTAL phi=%.3f iter=%d c=%.3f%+.3fi trigger=%s%s. %s"
        % (m["phi"], m["iter"], m["c_re"], m["c_im"], state, fd_s, rule)
    )


def attach(rec: dict, agent: str) -> dict:
    m = measure(agent)
    rec = dict(rec or {})
    rec["phi"] = m["phi"]
    rec["iter"] = m["iter"]
    rec["trigger"] = m["trigger"]
    rec["c_re"] = m["c_re"]
    rec["c_im"] = m["c_im"]
    if m.get("fd") is not None:
        rec["fd"] = m["fd"]
    return rec
