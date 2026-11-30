"""Walk the mock factory through one demo so the glasses simulator has something to show.

    python3 tools/hud_demo.py [times]

Needs the local backend (agent/server) and `aix preview ./hud --dev` running.
Only touches the mock factory on this Mac, never the Ubuntu server.
"""
import json
import sys
import time
import urllib.request

from mock_call import call as tool  # same folder: one tool call on the local mock

BASE = "http://localhost:8000"


def fire(robot, phase="dispatched"):
    body = json.dumps({"robot": robot, "phase": phase}).encode()
    urllib.request.urlopen(urllib.request.Request(
        f"{BASE}/mock/fire", data=body, headers={"Content-Type": "application/json"}), timeout=10)


# (what the screen should show, action, seconds to leave it on screen)
STEPS = [
    ("A · 대기", lambda: None, 4),
    ("A → C · 이동 중 · 상자 실음", lambda: tool("start_order"), 3),
    ("! B 정체", lambda: tool("set_incident", {"station": "B", "kind": "정체"}), 4),
    ("화재 · 운반 로봇 · 출동", lambda: fire("amr", "dispatched"), 4),
    ("화재 · 운반 로봇 · 진화 중", lambda: fire("amr", "spraying"), 4),
    ("화재 · 운반 로봇 · 진화 완료", lambda: fire("amr", "returning"), 4),
    ("화재 꺼짐", lambda: fire(None), 3),
    ("C → B · 이동 중", lambda: tool("move_robot", {"station": "B"}), 2),
    ("정지", lambda: tool("stop_all"), 4),
    ("B 정상", lambda: tool("set_incident", {"station": "B", "kind": "정상"}), 2),
    ("→ A · 이동 중", lambda: tool("move_robot", {"station": "A"}), 6),
]

if __name__ == "__main__":
    for round_number in range(int(sys.argv[1]) if len(sys.argv) > 1 else 1):
        for label, action, seconds in STEPS:
            action()
            print(f"[{round_number + 1}] {label}", flush=True)
            time.sleep(seconds)
