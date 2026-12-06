"""MCP server (streamable-HTTP) standing in for the factory MCP server on the
Ubuntu laptop. Same four tool names and arguments; state lives in memory.
Point MCP_ENDPOINT at the real server to stop using this one.

This module is mounted in-process by server.py at /mcp — it is not run
standalone. Add your tools here; each @mcp.tool()-decorated function is
automatically registered with the FastMCP instance."""
import hashlib
import json
import time
import os
from typing import Literal, Optional
from urllib.parse import urlparse

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

_endpoint = urlparse(os.getenv("MCP_ENDPOINT", ""))
_public_host = _endpoint.netloc
_public_origin = f"{_endpoint.scheme}://{_public_host}" if _endpoint.scheme and _public_host else ""

mcp = FastMCP(
    "recipe-agent-mcp",
    transport_security=TransportSecuritySettings(
        allowed_hosts=[
            "127.0.0.1:*",
            "localhost:*",
            "[::1]:*",
            *([_public_host] if _public_host else []),
        ],
        allowed_origins=[
            "http://127.0.0.1:*",
            "http://localhost:*",
            "http://[::1]:*",
            *([_public_origin] if _public_origin else []),
        ],
    ),
)


STATIONS = ("A", "B", "C")
MOVE_SECONDS = 5  # mock travel time; the real robot reports its own progress

_state = {"at": "A", "target": None, "arrive_at": 0.0, "order": False, "halted": False, "incidents": {}, "fire": None}

FIRE_ROBOTS = {"amr": "운반 로봇", "load_arm": "B 스테이션 로봇 팔", "unload_arm": "C 스테이션 로봇 팔"}
FIRE_PHASES = {
    "waiting": "{name}에 화재가 발생해 소방 로봇이 출동 승인을 기다리고 있습니다.",
    "dispatched": "{name}에 화재가 발생해 소방 로봇이 출동했습니다.",
    "spraying": "소방 로봇이 {name}의 불을 끄고 있습니다.",
    "returning": "소방 로봇이 {name}의 불을 끄고 복귀하고 있습니다.",
}


def set_fire(robot: Optional[str], phase: str = "waiting") -> dict:
    """Mock only: the real fire starts from a button in Isaac Sim, so this is not an MCP tool."""
    _state["fire"] = {"robot": robot, "name": FIRE_ROBOTS[robot], "phase": phase} if robot else None
    return _status()


def _settle() -> None:
    if _state["target"] and time.time() >= _state["arrive_at"]:
        _state["at"], _state["target"], _state["order"] = _state["target"], None, False


def _status() -> dict:
    """Same field names and values as the Ubuntu server's GET /status."""
    _settle()
    moving = _state["target"] is not None
    s = {
        "connected": True,
        "robot_at": None if moving else _state["at"],  # null between stations, like the real robot
        "moving": moving,
        "target": _state["target"],
        "cargo": "loaded" if _state["order"] else "empty",
        "order": "deliver" if _state["order"] else None,
        "halted": _state["halted"],
        "incidents": dict(_state["incidents"]),
        "fire": _state["fire"],
    }
    where = f"로봇은 {s['target']} 스테이션으로 이동 중입니다." if moving else f"로봇은 {s['robot_at']} 스테이션에 있습니다."
    fire = FIRE_PHASES[s["fire"]["phase"]].format(name=s["fire"]["name"]) + " " if s["fire"] else ""
    s["summary"] = fire + ("정지했습니다. " if s["halted"] else "") + where
    s["version"] = hashlib.md5(json.dumps(s, sort_keys=True).encode()).hexdigest()[:8]
    return s


@mcp.tool()
def get_factory_status() -> dict:
    """Return the robot position, whether it is moving, and open incidents per station."""
    print(f"[MCP TOOL CALLED] get_factory_status -> {_status()}", flush=True)
    return _status()


@mcp.tool()
def move_robot(station: Literal["A", "B", "C"]) -> dict:
    """Send the robot to station A, B or C."""
    _settle()
    _state["target"], _state["arrive_at"] = station, time.time() + MOVE_SECONDS
    _state["order"] = _state["halted"] = False
    print(f"[MCP TOOL CALLED] move_robot station={station}", flush=True)
    return _status()


@mcp.tool()
def start_order() -> dict:
    """Start one order: carry a box from station B to station C."""
    _settle()
    # shortcut: the mock skips loading at B and goes straight to C; the real server does both.
    _state["target"], _state["arrive_at"] = "C", time.time() + MOVE_SECONDS
    _state["order"], _state["halted"] = True, False
    print("[MCP TOOL CALLED] start_order", flush=True)
    return _status()


@mcp.tool()
def stop_all() -> dict:
    """Stop the robot immediately where it is."""
    _settle()
    _state["target"], _state["order"], _state["halted"] = None, False, True
    print("[MCP TOOL CALLED] stop_all", flush=True)
    return _status()


@mcp.tool()
def dispatch_fire_robot() -> dict:
    """Send the fire robot to a fire that is waiting for approval. Same answers as the Ubuntu server."""
    fire = _state["fire"]
    if not fire:
        answer = "지금은 화재가 없습니다."
    elif fire["phase"] != "waiting":
        answer = "소방 로봇은 이미 출동했습니다."
    else:
        fire["phase"] = "dispatched"
        answer = "소방 로봇을 출동시켰습니다."
    print(f"[MCP TOOL CALLED] dispatch_fire_robot -> {answer}", flush=True)
    return dict(_status(), summary=answer)


@mcp.tool()
def set_incident(station: Literal["A", "B", "C"], kind: Literal["정체", "고장", "정상"]) -> dict:
    """Mark an incident at a station; kind "정상" clears it."""
    if kind == "정상":
        _state["incidents"].pop(station, None)
    else:
        _state["incidents"][station] = kind
    print(f"[MCP TOOL CALLED] set_incident station={station} kind={kind}", flush=True)
    return _status()
