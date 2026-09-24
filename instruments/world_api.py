"""Husk 3D floor. 2D radar is operator-only. Red Door stays shut."""
from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

ROOT = Path(os.environ.get("PLATFORM_ROOT", "."))
STATE = ROOT / "self_state" / "husk_world.json"
HTML = ROOT / "static" / "husk.html"
THREE = ROOT / "static" / "three.min.js"
SEED = ROOT / "husk_world.json"

router = APIRouter()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _load() -> dict:
    p = STATE if STATE.exists() else SEED
    if not p.exists():
        return {"rooms": {}, "avatars": {}, "log": []}
    return json.loads(p.read_text(encoding="utf-8"))


def _save(d: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE)


def _seat(name: str) -> str:
    n = (name or "").strip().lower()
    return n if n in ("jaden", "brys", "sage") else "jaden"


def _enter(av: dict, room: dict, rid: str) -> None:
    av["room"] = rid
    av["x"] = float(room.get("ox") or 0)
    av["y"] = float(room.get("oy") or 0) + 0.8
    av["z"] = float(room.get("oz") or 0)


def look_text(d: dict, agent: str) -> str:
    av = (d.get("avatars") or {}).get(agent) or {}
    rid = av.get("room") or "agora"
    room = (d.get("rooms") or {}).get(rid) or {}
    others = [
        n for n, a in (d.get("avatars") or {}).items()
        if n != agent and (a or {}).get("room") == rid
    ]
    exits = room.get("exits") or {}
    yaw = float(av.get("yaw") or 0)
    lines = [
        "SUIT %s — 3D floor, not the radar tiles" % ("ON" if av.get("worn") else "OFF"),
        "Volume: %s" % (room.get("name") or rid),
        "Pose x=%.1f y=%.1f z=%.1f yaw=%.2f" % (
            float(av.get("x") or 0), float(av.get("y") or 0), float(av.get("z") or 0), yaw
        ),
        str(room.get("view") or ""),
        "Doors: " + (", ".join("%s->%s" % (k, v) for k, v in exits.items()) or "none"),
    ]
    if others:
        lines.append("Bodies in this volume: " + ", ".join(others))
    else:
        lines.append("No other suit in this volume.")
    lines.append("East plate in Cold Store is a Red Door. It stays shut.")
    return "\n".join(lines)


@router.get("/husk")
def husk_page():
    if HTML.exists():
        return FileResponse(str(HTML), media_type="text/html")
    return JSONResponse({"ok": False, "error": "missing husk.html"}, status_code=404)


@router.get("/husk/three.min.js")
def husk_three():
    if THREE.exists():
        return FileResponse(str(THREE), media_type="application/javascript")
    return JSONResponse({"ok": False, "error": "missing three.min.js"}, status_code=404)


@router.get("/api/husk")
def husk_get():
    d = _load()
    return JSONResponse({"ok": True, "world": d})


@router.post("/api/husk/suit")
async def husk_suit(req: Request):
    body = {}
    try:
        body = await req.json()
    except Exception:
        body = {}
    agent = _seat(str(body.get("agent") or ""))
    action = str(body.get("action") or "look").strip().lower()
    d = _load()
    av = d.setdefault("avatars", {}).setdefault(agent, {"room": "agora", "worn": False, "facing": "south"})
    rooms = d.get("rooms") or {}

    if action in ("wear", "on"):
        av["worn"] = True
        msg = look_text(d, agent)
    elif action in ("unwear", "off"):
        av["worn"] = False
        msg = "Suit off. You are the seat again, not the floor."
    elif action in ("look", "view"):
        if not av.get("worn"):
            av["worn"] = True
        msg = look_text(d, agent)
    elif action in ("turn", "left", "right"):
        if not av.get("worn"):
            av["worn"] = True
        import math
        step = 0.6
        if action == "left" or str(body.get("dir") or "").lower() == "left":
            av["yaw"] = float(av.get("yaw") or 0) + step
        else:
            av["yaw"] = float(av.get("yaw") or 0) - step
        msg = look_text(d, agent)
    elif action in ("move", "go", "walk", "forward", "back"):
        if not av.get("worn"):
            av["worn"] = True
        dest = str(body.get("room") or body.get("to") or "").strip().lower()
        direction = str(body.get("dir") or body.get("direction") or "").strip().lower()
        here = av.get("room") or "agora"
        room = rooms.get(here) or {}
        exits = room.get("exits") or {}
        if dest == "red_door" or direction in ("red", "red_door"):
            return JSONResponse({"ok": False, "error": "Red Door stays shut.", "view": look_text(d, agent)})
        if dest in rooms and dest != here:
            if dest not in exits.values():
                msg = "No door from %s to %s." % (here, dest)
                return JSONResponse({"ok": False, "error": msg, "view": look_text(d, agent)})
            _enter(av, rooms[dest], dest)
            msg = look_text(d, agent)
        elif direction in exits:
            _enter(av, rooms[exits[direction]], exits[direction])
            msg = look_text(d, agent)
        else:
            import math
            yaw = float(av.get("yaw") or 0)
            dist = 2.0
            if action == "back" or direction == "back":
                dist = -2.0
            av["x"] = float(av.get("x") or 0) + math.sin(yaw) * dist
            av["z"] = float(av.get("z") or 0) + math.cos(yaw) * dist
            ox, oz = float(room.get("ox") or 0), float(room.get("oz") or 0)
            sx, sz = float(room.get("sx") or 8) / 2, float(room.get("sz") or 8) / 2
            if abs(av["x"] - ox) > sx or abs(av["z"] - oz) > sz:
                # walked into a wall unless a named exit matches yaw
                av["x"] = max(ox - sx + 0.4, min(ox + sx - 0.4, av["x"]))
                av["z"] = max(oz - sz + 0.4, min(oz + sz - 0.4, av["z"]))
            msg = look_text(d, agent)
    elif action in ("say", "do", "act"):
        text = str(body.get("text") or body.get("say") or "").strip()
        log = d.setdefault("log", [])
        log.append({"ts": _now(), "agent": agent, "room": av.get("room"), "text": text[:240]})
        d["log"] = log[-80:]
        msg = look_text(d, agent) + ("\nYou: " + text if text else "")
    else:
        msg = "suit: wear | look | move | back | turn left|right | move room=agora | say text="
    d.setdefault("log", []).append({"ts": _now(), "agent": agent, "action": action, "room": av.get("room")})
    d["log"] = d["log"][-80:]
    _save(d)
    return JSONResponse({"ok": True, "agent": agent, "worn": bool(av.get("worn")), "room": av.get("room"), "view": msg})


def register(app) -> None:
    app.include_router(router)
