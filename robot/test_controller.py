"""제어 로직 자체 검증. 시뮬레이터와 ROS 그래프 없이 돈다.

실행: ROS 2 Jazzy가 source된 셸에서  .venv/bin/python test_controller.py
"""

import math
import re
from itertools import permutations

from layout import DROPOFF, FIRE_ROBOTS, PICKUP, STATIONS
from server import (
    ARRIVE_M,
    MAX_V,
    FIRE_NAMES,
    MAX_W,
    amr_on_fire,
    compose_status,
    drive_command,
    fire_announcement,
    fire_sentence,
    fire_texts,
    last_lines,
    order_step,
    parse_fire,
    station_at,
    status_fields,
)


def drive(start, yaw, goal, dt=0.05, limit_s=60.0):
    """차동구동 운동학으로 적분해 도착 지점과 걸린 시간을 돌려준다."""
    x, y = start
    for step in range(int(limit_s / dt)):
        v, w = drive_command(x, y, yaw, *goal)
        assert 0.0 <= v <= MAX_V and abs(w) <= MAX_W, (v, w)
        if v == 0.0 and w == 0.0:
            return x, y, step * dt
        x, y, yaw = x + v * math.cos(yaw) * dt, y + v * math.sin(yaw) * dt, yaw + w * dt
    raise AssertionError(f"{start} -> {goal}: {limit_s}초 안에 도착하지 못했다")


# 어느 스테이션에서 어느 방향을 보고 있든 다른 스테이션에 도착한다.
slowest = 0.0
for a, b in permutations(STATIONS, 2):
    for yaw in (0.0, math.pi / 2, math.pi, -math.pi / 2):
        x, y, t = drive(STATIONS[a], yaw, STATIONS[b])
        assert math.dist((x, y), STATIONS[b]) < ARRIVE_M, (a, b, yaw, x, y)
        slowest = max(slowest, t)

# 이미 목표 위에 있으면 움직이지 않는다.
assert drive_command(*STATIONS["A"], 0.0, *STATIONS["A"]) == (0.0, 0.0)

# 스테이션 판정: 위에 있으면 이름, 사이에 있으면 None.
assert all(station_at(*STATIONS[s]) == s for s in STATIONS)
assert station_at(3.0, 0.0) is None

# 음성 문장 규칙: 숫자나 JSON 기호가 없고, 이상 상황과 목적지가 문장에 들어간다.
cases = [
    (True, "A", None, {}),
    (True, None, "B", {"B": "정체"}),
    (True, None, None, {"A": "고장", "C": "정체"}),
    (False, None, None, {"B": "정체"}),
    (True, None, PICKUP, {}, "empty", "pickup"),
    (True, PICKUP, None, {}, "loading", "pickup"),
    (True, None, DROPOFF, {"A": "고장"}, "loaded", "deliver"),
    (True, DROPOFF, None, {}, "unloading", "deliver"),
    (True, DROPOFF, None, {}, "loaded", "deliver"),
    (True, "A", None, {}, "loaded", None),
    (True, None, PICKUP, {"B": "정체"}, "empty", "pickup", ("unload_arm", "dispatched")),
    (True, "A", None, {}, "empty", None, ("amr", "spraying")),
    (False, None, None, {}, "empty", None, ("load_arm", "returning")),
]
for case in cases:
    sentence = compose_status(*case)
    assert sentence and not re.search(r"[0-9{}\[\]\"]", sentence), sentence
    assert all(s in sentence and k in sentence for s, k in case[3].items()), sentence
    if case[0] and case[2]:
        assert case[2] in sentence, sentence
    if len(case) > 6:  # 화재는 맨 앞에서 스테이션과 함께 말한다
        assert FIRE_NAMES[case[6][0]] in sentence.split(".")[0] and "모든 스테이션은 정상" not in sentence, sentence

# /fire 메시지 해석: 알 수 없는 값은 화재 없음으로 본다.
assert parse_fire("amr:spraying") == ("amr", "spraying") and parse_fire("none") is None
assert parse_fire("C:spraying") is None and parse_fire("amr:burning") is None
assert set(FIRE_NAMES) == set(FIRE_ROBOTS)  # 시뮬레이터가 보내는 이름과 서버가 아는 이름이 같다
# 맥북과의 약속: 불이 난 동안 summary의 첫 문장(". "으로 자른 것)이 곧 화재 문장이다. 맥북은 이것을 Agora speak로 말한다.
for robot_key in FIRE_NAMES:
    for phase in ("dispatched", "spraying", "returning"):
        alarm = fire_sentence((robot_key, phase))
        assert alarm.endswith(".") and ". " not in alarm, alarm
        for incidents_case in ({}, {"B": "정체"}):
            summary = compose_status(True, None, "C", incidents_case, "loaded", "deliver", (robot_key, phase))
            assert summary.split(". ")[0] + "." == alarm, summary
assert "껐" in fire_sentence(("amr", "returning"))  # 복귀 단계의 첫 문장은 "불을 껐다"는 뜻이다
assert amr_on_fire(("amr", "spraying")) and not amr_on_fire(("amr", "returning")) and not amr_on_fire(("load_arm", "spraying"))
# 안경 대화에 먼저 말하는 화재 알림: 불이 난 순간 한 번, 꺼진 순간 한 번. 그 사이와 불이 없을 때는 말하지 않는다.
said = []
for before, now in zip([None, None, ("amr", "dispatched"), ("amr", "spraying"), ("amr", "returning")],
                       [None, ("amr", "dispatched"), ("amr", "spraying"), ("amr", "returning"), None]):
    said.append(fire_announcement(before, now))
assert said == [None, fire_sentence(("amr", "dispatched")), None, fire_sentence(("amr", "returning")), None], said

# 주문 한 건: 상자가 실리면 DROPOFF로 출발하고, 내려지면 끝난다. 그 사이에는 기다린다.
order, went = "pickup", []
for cargo in ("empty", "loading", "loaded", "loaded", "unloading", "empty"):
    order, station = order_step(order, cargo)
    went.append(station)
assert order is None and went == [None, None, DROPOFF, None, None, None], (order, went)
assert order_step(None, "loaded") == (None, None)  # 주문이 없으면 실려 있어도 스스로 움직이지 않는다

# HUD 상태: 같은 상태면 version이 같고, 상자 상태 하나만 바뀌어도 version이 바뀐다(롱폴링이 깨어나는 조건).
loading = status_fields(True, PICKUP, None, {}, "loading", "pickup", False)
assert loading["version"] == status_fields(True, PICKUP, None, {}, "loading", "pickup", False)["version"]
assert loading["version"] != status_fields(True, PICKUP, None, {}, "loaded", "pickup", False)["version"]
assert loading["moving"] is False and status_fields(True, None, DROPOFF, {}, "loaded", "deliver", False)["moving"] is True
burning = status_fields(True, PICKUP, None, {}, "loading", "pickup", False, ("load_arm", "dispatched"))
assert burning["fire"] == {"robot": "load_arm", "name": FIRE_NAMES["load_arm"], "phase": "dispatched"} and burning["version"] != loading["version"]
assert loading["fire"] is None

# 안경 자막: 대화 기록의 마지막 사용자 말과 에이전트 말. 자막이 바뀌면 version도 바뀌어야 안경의 기다리는 요청이 돌아온다
from types import SimpleNamespace as Line

said = [Line(role="assistant", content="공장 관제 보조입니다."), Line(role="user", content="주문 시작해"), Line(role="assistant", content="주문을 접수했습니다.")]
assert last_lines(said) == {"user": "주문 시작해", "agent": "주문을 접수했습니다."}
assert last_lines(said[:1]) == {"user": "", "agent": "공장 관제 보조입니다."} and last_lines(None) == {"user": "", "agent": ""}
assert loading["talk"] is None
assert status_fields(True, PICKUP, None, {}, "loading", "pickup", False, None, last_lines(said))["version"] != loading["version"]

# 화재 알림은 대화 언어마다 한 문장씩: 불난 순간은 출동, 꺼진 순간은 복귀
started, put_out = fire_texts(("amr", "dispatched")), fire_texts(("unload_arm", "returning"))
assert set(started) == {"ko", "en", "zh"} and started["ko"] == fire_sentence(("amr", "dispatched"))
assert started["en"] == "Fire alert. The transport robot is on fire. The fire robot is on its way.", started["en"]
assert put_out["en"] == f"The fire on the robot arm at station {DROPOFF} is out. The fire robot is returning." and DROPOFF in put_out["zh"]

print(f"OK (가장 긴 이동 {slowest:.1f}초)")
