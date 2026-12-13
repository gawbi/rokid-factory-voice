"""공장 MCP 서버. 음성 에이전트의 고수준 명령(도구 6개)을 ROS 2로 옮긴다.

    MCP (streamable HTTP, /mcp)  ->  /cmd_vel 발행, /odom 구독  ->  Isaac Sim 또는 실제 AMR
                                     /work_enable 발행, /cargo 구독  ->  스테이션의 팔(scenario.py)
                                     /fire 구독, /fire_dispatch 발행  ->  화재와 소방 로봇(firefighter.py)
    GET /status                  ->  안경 HUD용 JSON (화재 포함)

실행: ROS 2 Jazzy가 source되고 MCP_TOKEN이 설정된 셸에서  .venv/bin/python server.py
"""

import asyncio
import functools
import hashlib
import hmac
import json
import math
import os
import random
import threading
import time
from typing import Literal

import rclpy
import uvicorn
from geometry_msgs.msg import Twist
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from std_msgs.msg import Bool, String

from layout import DROPOFF, PICKUP, STATIONS

Station = Literal["A", "B", "C"]
Incident = Literal["정체", "고장", "정상"]

MAX_V = 1.0  # m/s. iw.hub 한계(2.2)보다 낮게 잡아 화면에서 따라가기 좋게 한다
MAX_W = 1.0  # rad/s
ARRIVE_M = 0.10  # 목표까지 이 거리 안이면 도착
AT_STATION_M = 0.5  # 이 거리 안이면 "그 스테이션에 있다"고 말한다
ODOM_TIMEOUT_S = 2.0  # /odom이 이만큼 끊기면 연결이 끊긴 것으로 본다
LONG_POLL_S = 25.0  # /status?since= 가 변화를 기다리는 최대 시간


def drive_command(x: float, y: float, yaw: float, gx: float, gy: float) -> tuple[float, float]:
    """현재 자세에서 목표점으로 가는 (선속도 m/s, 각속도 rad/s). 도착했으면 (0, 0)."""
    dist = math.hypot(gx - x, gy - y)
    if dist < ARRIVE_M:
        return 0.0, 0.0
    err = math.atan2(gy - y, gx - x) - yaw
    err = math.atan2(math.sin(err), math.cos(err))  # -pi..pi 로 접는다
    w = max(-MAX_W, min(MAX_W, 2.0 * err))
    # 방향이 맞을수록 빠르게 간다. 90도 넘게 틀어져 있으면 제자리에서 돈다.
    v = min(MAX_V, max(0.15, dist)) * max(0.0, math.cos(err))
    return v, w


def station_at(x: float, y: float) -> str | None:
    """(x, y)가 어느 스테이션 위에 있으면 그 이름, 아니면 None."""
    name = min(STATIONS, key=lambda s: math.dist((x, y), STATIONS[s]))
    return name if math.dist((x, y), STATIONS[name]) < AT_STATION_M else None


def order_step(order: str | None, cargo: str) -> tuple[str | None, str | None]:
    """주문을 한 단계 진행한다. (다음 단계, 새로 갈 스테이션 또는 None)을 돌려준다.

    pickup: PICKUP에서 상자가 실리기를 기다린다 -> deliver: DROPOFF에서 내려지기를 기다린다 -> 끝(None).
    """
    if order == "pickup" and cargo == "loaded":
        return "deliver", DROPOFF
    if order == "deliver" and cargo == "empty":
        return None, None
    return order, None


ALL_OK = " 모든 스테이션은 정상입니다."
FIRE_NAMES = {"amr": "운반 로봇", "load_arm": f"{PICKUP} 스테이션 로봇 팔", "unload_arm": f"{DROPOFF} 스테이션 로봇 팔"}
BURNING = ("waiting", "dispatched", "spraying")  # 불이 붙어 있는 단계
FIRE_STATIONS = {"load_arm": PICKUP, "unload_arm": DROPOFF}  # 팔에 불이 나면 그 스테이션이 불난 곳이다
FIRE_SENTENCES = {
    "waiting": "{}에 화재가 발생해 소방 로봇이 출동 승인을 기다리고 있습니다.",
    "dispatched": "{}에 화재가 발생해 소방 로봇이 출동했습니다.",
    "spraying": "소방 로봇이 {}의 불을 끄고 있습니다.",
    "returning": "{}의 불을 껐고 소방 로봇이 복귀하고 있습니다.",
}


def parse_fire(data: str) -> tuple[str, str] | None:
    """/fire 메시지 "amr:spraying" -> ("amr", "spraying"). "none"이나 알 수 없는 값은 None."""
    target, _, phase = data.partition(":")
    return (target, phase) if target in FIRE_NAMES and phase in FIRE_SENTENCES else None


def fire_sentence(fire: tuple[str, str]) -> str:
    return FIRE_SENTENCES[fire[1]].format(FIRE_NAMES[fire[0]])


# 안경 대화가 영어나 중국어일 때 말할 화재 문장. 맥북 fire_watch.py와 같은 표현이다
FIRE_ROBOTS = {
    "en": {"amr": "transport robot", "load_arm": f"robot arm at station {PICKUP}", "unload_arm": f"robot arm at station {DROPOFF}"},
    "zh": {"amr": "运输机器人", "load_arm": f"{PICKUP}站机械臂", "unload_arm": f"{DROPOFF}站机械臂"},
}
FIRE_WAITING = {
    "en": "Fire alert. The {robot} is on fire. Shall I send the fire robot?",
    "zh": "火警。{robot}起火。要派出消防机器人吗？",
}
FIRE_STARTED = {
    "en": "Fire alert. The {robot} is on fire. The fire robot is on its way.",
    "zh": "火警。{robot}起火，消防机器人已出动。",
}
FIRE_PUT_OUT = {
    "en": "The fire on the {robot} is out. The fire robot is returning.",
    "zh": "{robot}的火已扑灭，消防机器人正在返回。",
}


def fire_texts(fire: tuple[str, str]) -> dict[str, str]:
    """언어 코드별 화재 문장. 에이전트는 대화마다 그 대화의 언어 문장을 말한다."""
    wording = {"waiting": FIRE_WAITING, "returning": FIRE_PUT_OUT}.get(fire[1], FIRE_STARTED)
    return {"ko": fire_sentence(fire)} | {code: s.format(robot=FIRE_ROBOTS[code][fire[0]]) for code, s in wording.items()}


def amr_on_fire(fire: tuple[str, str] | None) -> bool:
    """AMR이 불타는 중인가(분사가 끝나 복귀 단계면 이미 꺼진 것으로 본다)."""
    return bool(fire) and fire[0] == "amr" and fire[1] in BURNING


def burning_station(fire: tuple[str, str] | None) -> str | None:
    """팔에 불이 붙어 있는 스테이션. 운반 로봇을 그리로 보내지 않는다."""
    return FIRE_STATIONS.get(fire[0]) if fire and fire[1] in BURNING else None


def fire_announcement(before: tuple[str, str] | None, fire: tuple[str, str] | None) -> str | None:
    """에이전트가 먼저 말할 문장: 불이 난 순간과 꺼진 순간에만. 맥북 fire_watch.py의 announcement와 같은 규칙."""
    if fire and (before is None or (fire[1] == "returning" and before[1] != "returning")):
        return fire_sentence(fire)
    return None


def compose_status(
    connected: bool,
    at: str | None,
    goal: str | None,
    incidents: dict[str, str],
    cargo: str = "empty",
    order: str | None = None,
    fire: tuple[str, str] | None = None,
) -> str:
    """get_factory_status가 음성으로 읽어 줄 한국어 한두 문장을 만든다.

    connected: /odom이 살아 있는가.
    at: 로봇이 서 있는 스테이션 이름. 스테이션 위가 아니면 None.
    goal: 이동 중인 목적지. 이동 중이 아니면 None.
    incidents: {"B": "정체"} 처럼 이상이 있는 스테이션만 담긴다.
    cargo: empty(빈 차), loading(팔이 싣는 중), loaded(상자를 실음), unloading(팔이 내리는 중).
    order: 처리 중인 주문의 단계(pickup, deliver). 주문이 없으면 None.
    fire: (불난 로봇, 단계) 화재가 진행 중이면. 로봇은 FIRE_NAMES의 키, 단계는 waiting, dispatched, spraying, returning.
    규칙: 좌표, 숫자, JSON을 넣지 않는다. 귀로 한 번 듣고 이해되는 길이로.
    """
    # 화재는 가장 급하므로 맨 앞에 말한다.
    robot = _compose_robot(connected, at, goal, incidents, cargo, order)
    if not fire:
        return robot
    return fire_sentence(fire) + " " + robot.removesuffix(ALL_OK)  # 불이 난 동안 "모두 정상"이라 하지 않는다


def _compose_robot(connected, at, goal, incidents, cargo, order) -> str:
    # TODO(human): 아래는 동작만 하는 기본 문장이다. 데모에서 들릴 말투와 순서로 다듬는다.
    if not connected:
        robot = "로봇과 연결이 끊겨 위치를 알 수 없습니다."
    elif goal and cargo == "loaded":
        robot = f"로봇은 상자를 싣고 {goal} 스테이션으로 이동 중입니다."
    elif goal and order:
        robot = f"로봇은 주문받은 상자를 가지러 {goal} 스테이션으로 이동 중입니다."
    elif goal:
        robot = f"로봇은 {goal} 스테이션으로 이동 중입니다."
    elif cargo == "loading":
        robot = f"{PICKUP} 스테이션에서 로봇 팔이 상자를 싣고 있습니다."
    elif cargo == "unloading":
        robot = f"{DROPOFF} 스테이션에서 로봇 팔이 상자를 내리고 있습니다."
    elif at and order:
        robot = f"로봇은 {at} 스테이션에서 주문을 처리하고 있습니다."
    elif at and cargo == "loaded":
        robot = f"로봇은 상자를 실은 채 {at} 스테이션에 있습니다."
    elif at:
        robot = f"로봇은 {at} 스테이션에 있습니다."
    else:
        robot = "로봇은 스테이션 사이에 멈춰 있습니다."
    if not incidents:
        return robot + ALL_OK
    return robot + " " + " ".join(f"{s} 스테이션에 {k} 상황이 발생했습니다." for s, k in sorted(incidents.items()))


def status_fields(
    connected: bool,
    at: str | None,
    goal: str | None,
    incidents: dict[str, str],
    cargo: str,
    order: str | None,
    halted: bool,
    fire: tuple[str, str] | None = None,
    talk: dict | None = None,
) -> dict:
    """안경 HUD용 상태. 좌표는 넣지 않으므로 이동 중에는 version이 그대로이고, 상태가 바뀔 때만 바뀐다.

    talk: 이 서버가 켠 대화의 자막 {"user": 사용자의 마지막 문장, "agent": 에이전트의 마지막 문장}. 대화가 없으면 None.
    """
    fields = {
        "talk": talk,
        "fire": {"robot": fire[0], "name": FIRE_NAMES[fire[0]], "phase": fire[1]} if fire else None,
        "connected": connected,
        "robot_at": at,
        "moving": goal is not None,
        "target": goal,
        "cargo": cargo,
        "order": order,
        "halted": halted,
        "incidents": incidents,
        "summary": compose_status(connected, at, goal, incidents, cargo, order, fire),
    }
    fields["version"] = hashlib.sha1(json.dumps(fields, sort_keys=True).encode()).hexdigest()[:8]
    return fields


class Robot(Node):
    """/odom을 듣고 /cmd_vel을 20Hz로 계속 낸다. 목표가 없으면 0을 낸다.

    Isaac의 Twist 구독 노드는 마지막 명령을 유지하므로, 정지를 "기본으로 계속 내는 값"으로 둬야
    stop_all이 어떤 상태에서도 다음 틱(50ms)에 먹힌다.
    """

    def __init__(self):
        super().__init__("factory_mcp")
        self.lock = threading.Lock()  # goal, order, halted는 도구(HTTP) 스레드와 타이머 스레드가 함께 만진다
        self.goal: str | None = None
        self.order: str | None = None  # 처리 중인 주문의 단계(order_step 참고)
        self.halted = False  # stop_all 이후 True. 다음 이동이나 주문 명령이 풀어 준다
        self.cargo = "empty"
        self.fire: tuple[str, str] | None = None
        self.approved = False  # 사용자가 소방 로봇 출동을 승인했다(dispatch_fire_robot). 불이 waiting을 벗어나면 꺼진다
        self.pose: tuple[float, float, float] | None = None  # x, y, yaw
        self.pose_time = float("-inf")
        self.pub = self.create_publisher(Twist, "/cmd_vel", 10)
        # 팔과 컨베이어의 작업 허가. /cmd_vel과 같은 이유로 20Hz로 계속 내고, 끊기면 그쪽이 선다.
        self.enable_pub = self.create_publisher(Bool, "/work_enable", 10)
        self.dispatch_pub = self.create_publisher(String, "/fire_dispatch", 10)
        self.create_subscription(Odometry, "/odom", self.on_odom, 10)
        self.create_subscription(String, "/cargo", lambda msg: setattr(self, "cargo", msg.data), 10)
        self.create_subscription(String, "/fire", lambda msg: setattr(self, "fire", parse_fire(msg.data)), 10)
        self.create_timer(0.05, self.tick)

    def on_odom(self, msg: Odometry):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        self.pose, self.pose_time = (p.x, p.y, yaw), time.monotonic()

    def connected(self) -> bool:
        return time.monotonic() - self.pose_time < ODOM_TIMEOUT_S

    def tick(self):
        cmd = Twist()
        with self.lock:
            if not self.connected():
                self.goal = self.order = None  # 위치를 모르는 채로 달리지 않는다. 다시 연결돼도 저절로 출발하지 않는다.
            if amr_on_fire(self.fire):
                self.goal = self.order = None  # 불붙은 AMR은 그 자리에 세운다. 주문도 취소한다.
            self.order, station = order_step(self.order, self.cargo)
            if station:
                self.goal = station
            if self.goal:
                cmd.linear.x, cmd.angular.z = drive_command(*self.pose, *STATIONS[self.goal])
                if cmd.linear.x == 0.0 and cmd.angular.z == 0.0:
                    self.goal = None  # 도착
            enable = not self.halted
            self.approved = self.approved and bool(self.fire) and self.fire[1] == "waiting"
            go = self.approved
        self.pub.publish(cmd)
        self.enable_pub.publish(Bool(data=enable))
        if go:  # /cmd_vel처럼 계속 낸다: 소방 로봇이 출동 단계로 넘어갈 때까지
            self.dispatch_pub.publish(String(data="go"))


robot: Robot  # main()에서 만든다
incidents: dict[str, str] = {}  # 데모용 상태. 서버를 다시 켜면 비워진다

# 터널 뒤에서는 Host 헤더가 공개 주소로 오므로 허용 목록에 없으면 SDK가 421로 거부한다.
PUBLIC_HOST = os.environ.get("PUBLIC_HOST", "")
mcp = FastMCP(
    "factory",
    stateless_http=True,  # initialize 없이 요청 하나로 끝난다
    json_response=True,  # SSE 대신 JSON 한 덩어리
    transport_security=TransportSecuritySettings(
        allowed_hosts=["127.0.0.1:*", "localhost:*"] + ([PUBLIC_HOST, PUBLIC_HOST + ":*"] if PUBLIC_HOST else [])
    ),
)


AMR_BURNING = "운반 로봇에 불이 나 있어 지금은 움직일 수 없습니다."


def alarmed(tool):
    """불이 난 동안에는 도구 응답 끝에 화재 문장을 붙인다. 상황을 묻지 않아도 에이전트가 화재를 알게 된다."""

    @functools.wraps(tool)  # 이름, 설명, 인자 타입을 그대로 두어야 MCP 도구 목록이 바뀌지 않는다
    def wrapper(*args, **kwargs):
        print(f"[TOOL] {time.strftime('%H:%M:%S')} {tool.__name__} {kwargs or ''}", flush=True)  # 음성 시험에서 어떤 도구가 불렸는지 보려고
        text, fire = tool(*args, **kwargs), robot.fire
        if robot.approved:  # 방금 출동이 승인됐다: 아직 waiting으로 보이므로 "승인을 기다린다"는 문장을 붙이지 않는다
            return text
        return f"{text} {fire_sentence(fire)}" if fire else text

    return wrapper


# structured_output=False: 음성용 문장만 내보낸다(SDK가 붙이는 {"result": ...} 래퍼 없음).
@mcp.tool(structured_output=False)
def get_factory_status() -> str:
    """공장 현황을 한국어로 알려 준다: 로봇 위치와 이동 여부, 주문과 상자 상태, 스테이션별 이상 상황, 로봇 화재와 소방 로봇의 진행."""
    print(f"[TOOL] {time.strftime('%H:%M:%S')} get_factory_status", flush=True)
    connected = robot.connected()
    at = station_at(*robot.pose[:2]) if connected else None
    return compose_status(connected, at, robot.goal, dict(incidents), robot.cargo, robot.order, robot.fire)


@mcp.tool(structured_output=False)
@alarmed
def move_robot(station: Station) -> str:
    """로봇을 A, B, C 중 한 스테이션으로 보낸다. 바로 출발하며 도착을 기다리지 않는다. 진행 중인 주문은 취소된다."""
    if not robot.connected():
        return "로봇과 연결되지 않아 출발할 수 없습니다."
    with robot.lock:
        if burning_station(robot.fire) == station:
            if robot.fire[1] == "waiting":  # 불난 곳으로 "보내"라는 말은 소방 로봇을 보내라는 승인으로 듣는다
                robot.approved, robot.halted = True, False
                return f"{station} 스테이션은 불이 나 있어 운반 로봇 대신 소방 로봇을 출동시켰습니다."
            return f"{station} 스테이션에 불이 나 있어 운반 로봇을 보낼 수 없습니다."
        robot.halted, robot.order = False, None  # 멈춰 있던 소방 로봇도 이 명령으로 다시 움직인다
        if amr_on_fire(robot.fire):
            return AMR_BURNING
        if robot.goal is None and station_at(*robot.pose[:2]) == station:
            return f"로봇은 이미 {station} 스테이션에 있습니다."
        robot.goal = station
    return f"{station} 스테이션으로 출발했습니다."


@mcp.tool(
    structured_output=False,
    description=f"주문 한 건을 처리한다: 로봇이 {PICKUP} 스테이션에서 상자를 싣고 {DROPOFF} 스테이션으로 나른다. "
    "멈춘 주문을 이어 갈 때(\"다시 가\", \"계속해\")도 이것을 부른다: 상자를 싣고 있으면 바로 "
    f"{DROPOFF} 스테이션으로 간다. 접수만 하고 바로 돌아오며, 진행 상황은 get_factory_status로 확인한다.",
)
@alarmed
def start_order() -> str:
    if not robot.connected():
        return "로봇과 연결되지 않아 주문을 시작할 수 없습니다."
    with robot.lock:
        if robot.order:
            return "이미 주문을 처리하고 있습니다."
        if station := burning_station(robot.fire):
            return f"{station} 스테이션에 불이 나 있어 지금은 주문을 시작할 수 없습니다."
        robot.halted = False
        if amr_on_fire(robot.fire):
            return AMR_BURNING
        if robot.cargo in ("loaded", "unloading"):  # 멈췄던 주문을 이어 갈 때: 상자가 실려 있거나 내리던 중이면 B를 건너뛴다
            robot.order, robot.goal = "deliver", DROPOFF
            return f"주문을 접수했습니다. 싣고 있던 상자를 {DROPOFF} 스테이션으로 나릅니다."
        robot.order, robot.goal = "pickup", PICKUP
    return f"주문을 접수했습니다. 로봇이 {PICKUP} 스테이션에서 상자를 싣고 {DROPOFF} 스테이션으로 나릅니다."


@mcp.tool(structured_output=False)
@alarmed
def stop_all() -> str:
    """모든 로봇을 즉시 정지시킨다(이동 로봇, 로봇 팔, 소방 로봇 모두). 진행 중인 주문은 취소된다. 언제든 부를 수 있다."""
    with robot.lock:
        robot.goal = robot.order = None
        robot.halted = True
    return "모든 로봇을 정지시켰습니다."


@mcp.tool(structured_output=False)
def dispatch_fire_robot() -> str:
    """화재 알림 뒤 사용자가 승인하면("출동시켜", "보내", "불 꺼", "yes", "send it") 소방 로봇을 출동시킨다. 소방 로봇은 이 승인이
    있어야 움직인다. 불이 없거나 이미 출동했으면 지금 상태를 알려 준다. 불과 관련해 move_robot이나 set_incident를 부르지 않는다."""
    print(f"[TOOL] {time.strftime('%H:%M:%S')} dispatch_fire_robot", flush=True)
    with robot.lock:
        fire = robot.fire
        if not fire:
            return "지금은 화재가 없습니다."
        if fire[1] != "waiting":
            return fire_sentence(fire)
        robot.approved, robot.halted = True, False  # 정지 중이었어도 승인하면 소방 로봇이 움직인다
    return "소방 로봇을 출동시켰습니다."


@mcp.tool(structured_output=False)
@alarmed
def set_incident(station: Station, kind: Incident) -> str:
    """데모용으로 스테이션에 이상 상황을 표시한다. kind는 정체, 고장, 정상 중 하나이며 '정상'은 해제다."""
    if kind == "정상":
        incidents.pop(station, None)
        return f"{station} 스테이션을 정상으로 되돌렸습니다."
    incidents[station] = kind
    return f"{station} 스테이션에 {kind} 상황을 표시했습니다."


def current_status() -> dict:
    connected = robot.connected()
    with robot.lock:
        goal, order, halted = robot.goal, robot.order, robot.halted
    at = station_at(*robot.pose[:2]) if connected else None
    return status_fields(connected, at, goal, dict(incidents), robot.cargo, order, halted, robot.fire, talk)


@mcp.custom_route("/status", methods=["GET"])
async def status(request):
    """안경 HUD용 읽기 전용 상태(JSON). ?since=<version>을 주면 상태가 바뀌거나 25초가 지날 때까지 기다렸다가 답한다.

    ngrok 무료 플랜은 월 20,000요청이라 1초 폴링이면 반나절에 바닥난다. 롱폴링은 변화가 있을 때만 요청이 생긴다.
    """
    since = request.query_params.get("since")
    snap, deadline = current_status(), time.monotonic() + LONG_POLL_S
    while snap["version"] == since and time.monotonic() < deadline:
        await asyncio.sleep(0.2)
        snap = current_status()
    return JSONResponse(snap)


# 안경에서 말하기: 안경 앱(agora-aiui-sdk 직접 연결)이 부르는 시작 도우미. 요청·응답 모양은 맥북 agent/server/src/server.py와 같다.
# Agora 요금을 쓰므로 다른 경로와 똑같이 Bearer 토큰 뒤에 있다.
WHIP_BASE_URL = os.environ.get("AGORA_WHIP_BASE_URL", "https://ap-webrtc-whip.ap.sd-rtn.com")
voice_agent = None  # agent.Agent. AGORA_APP_ID가 없어도 로봇 도구는 돌아야 하므로 처음 쓸 때 만든다
fire_task = None
talk = None  # 안경 자막. talk_watch가 채운다
talk_agent = None  # talk을 채우는 대화의 agent_id. 새 대화가 켜지면 그쪽으로 넘어간다


def get_voice_agent():
    global voice_agent
    if voice_agent is None:
        os.environ.setdefault("MCP_ENDPOINT", f"https://{PUBLIC_HOST}/mcp")  # Agora 클라우드가 부르는 이 서버의 공개 주소
        from agent import Agent  # 맥북 agent.py 사본. agora-agents가 없으면 여기서만 실패한다

        voice_agent = Agent()
    return voice_agent


async def fire_watch():
    """이 서버가 시작한 대화에 화재 시작과 진화 완료를 먼저 말한다. 대화가 없으면 끝난다."""
    before = None
    while voice_agent.has_sessions():
        fire = robot.fire
        if fire_announcement(before, fire):
            await voice_agent.say(fire_texts(fire))
        before = fire
        await asyncio.sleep(0.2)


def last_lines(contents) -> dict:
    """Agora 대화 기록(오래된 것부터)에서 사용자와 에이전트의 마지막 문장."""
    last = {c.role: c.content for c in contents or []}  # 같은 역할은 뒤의 것이 남는다
    return {"user": last.get("user") or "", "agent": last.get("assistant") or ""}


async def talk_watch(agent_id: str, channel: str, agent_uid: int):
    """대화가 켜져 있는 동안 1초마다 Agora 대화 기록을 읽어 talk에 둔다. 대화가 꺼지면(404) None으로 돌린다."""
    global talk, talk_agent
    from agora_agent.agentkit import generate_convo_ai_token

    app = os.environ["AGORA_APP_ID"]
    token = generate_convo_ai_token(app, os.environ["AGORA_APP_CERTIFICATE"], channel_name=channel, uid=agent_uid)
    options = {"additional_headers": {"Authorization": "agora token=" + token}}
    talk_agent, talk = agent_id, {"user": "", "agent": ""}
    while talk_agent == agent_id:
        try:
            history = await voice_agent.client.agents.get_history(app, agent_id, request_options=options)
        except Exception as e:
            if getattr(e, "status_code", None) == 404:  # TaskNotFound: 대화가 끝났다
                break
            await asyncio.sleep(1)  # 일시 오류는 다음 번에 다시 읽는다
            continue
        if talk_agent == agent_id:
            talk = last_lines(history.contents)
        await asyncio.sleep(1)
    if talk_agent == agent_id:
        talk_agent = talk = None


def voice_route(path):
    """도우미 경로 공통: 설정·요청 오류를 HTML 오류 페이지 대신 JSON으로 돌려준다(안경 앱이 detail을 읽는다)."""

    def register(handler):
        @mcp.custom_route(path, methods=["POST"])
        @functools.wraps(handler)
        async def route(request):
            try:
                return JSONResponse(await handler(request))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as e:
                return JSONResponse({"detail": f"{type(e).__name__}: {e}"}, status_code=400)
            except Exception as e:  # Agora 쪽 실패. 안경 앱에 이유를 보여 주고 서버는 계속 돈다
                return JSONResponse({"detail": f"{type(e).__name__}: {e}"}, status_code=502)

        return route

    return register


@voice_route("/whip_credentials")
async def whip_credentials(request):
    """안경 앱이 소리를 잇는 10분짜리 WHIP 자격. 이어서 같은 채널·계정으로 /startAgent(stringUid: true)를 부른다."""
    from whip import create_whip_token

    channel = f"mcp-{int(time.time())}-{random.randint(1000, 9999)}"
    return {
        "base_url": WHIP_BASE_URL,
        "channel_name": channel,
        "uid": str(random.randint(1000, 9999999)),
        "agent_uid": random.randint(10000000, 99999999),
        "token": create_whip_token(os.environ["AGORA_APP_ID"], os.environ["AGORA_APP_CERTIFICATE"], channel),
    }


@voice_route("/startAgent")
async def start_agent(request):
    global fire_task
    body = await request.json()
    result = await get_voice_agent().start(
        channel_name=body["channelName"],
        agent_uid=int(body["rtcUid"]),
        user_uid=int(body["userUid"]),
        output_audio_codec=(body.get("parameters") or {}).get("output_audio_codec"),
        agent_mode=body.get("agentMode", "pipeline"),
        string_uid=bool(body.get("stringUid", False)),
        language=body.get("language"),  # "en" | "zh" | "ko". 없으면 agent.py의 AGENT_LANGUAGE(기본 en)
    )
    if fire_task is None or fire_task.done():
        fire_task = asyncio.create_task(fire_watch())
    asyncio.create_task(talk_watch(result["agent_id"], body["channelName"], int(body["rtcUid"])))
    return {"code": 0, "msg": "success", "data": result}


@voice_route("/stopAgent")
async def stop_agent(request):
    global talk, talk_agent
    agent_id = (await request.json())["agentId"]
    await get_voice_agent().stop(agent_id)
    if talk_agent == agent_id:
        talk_agent = talk = None
    return {"code": 0, "msg": "success"}


def require_token(app, token: bytes):
    """Authorization: Bearer <token> 이 아닌 HTTP 요청은 401로 돌려보낸다."""

    async def guarded(scope, receive, send):
        if scope["type"] == "http" and not hmac.compare_digest(
            dict(scope["headers"]).get(b"authorization", b""), b"Bearer " + token
        ):
            await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"text/plain")]})
            await send({"type": "http.response.body", "body": b"unauthorized"})
            return
        await app(scope, receive, send)  # lifespan 이벤트는 그대로 통과시켜야 SDK가 뜬다

    return guarded


def main():
    global robot
    token = os.environ.get("MCP_TOKEN", "").encode()
    assert token, "MCP_TOKEN이 비어 있습니다. 토큰 없이 로봇 제어를 공개하지 않습니다."
    # 시그널은 uvicorn만 받는다. rclpy까지 받으면 종료 순서가 꼬여 프로세스가 abort한다.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    robot = Robot()
    executor = SingleThreadedExecutor()
    executor.add_node(robot)
    spin = threading.Thread(target=executor.spin, daemon=True)
    spin.start()
    try:
        # CORS를 토큰 검사 바깥에 둔다. 브라우저의 사전 요청(OPTIONS)에는 토큰이 실리지 않기 때문이다.
        app = CORSMiddleware(
            require_token(mcp.streamable_http_app(), token),
            allow_origins=["*"],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type", "ngrok-skip-browser-warning"],
        )
        uvicorn.run(app, host="127.0.0.1", port=8000)
    finally:
        with robot.lock:
            robot.goal = None
        robot.pub.publish(Twist())  # 내려가면서 정지 명령을 남긴다
        time.sleep(0.2)  # DDS가 내보낼 시간
        # shortcut: 서버가 비정상 종료하면 sim은 마지막 속도를 유지한다. 실제 로봇으로 갈 때는 로봇 쪽 cmd_vel 타임아웃이 필요하다.
        executor.shutdown(timeout_sec=1.0)
        spin.join(timeout=1.0)
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
