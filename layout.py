"""스테이션 배치의 단일 출처. sim.py(바닥 표식)와 server.py(이동 목표)가 함께 임포트한다.

좌표는 월드 기준 미터 (x, y). 로봇은 A(원점)에서 +X를 보고 시작한다.
오도메트리는 시작 자세 기준이므로, 이렇게 두면 /odom 좌표가 곧 월드 좌표다.
A를 원점에서 옮기면 이 전제가 깨지니 server.py에 오프셋을 더해야 한다.
"""

STATIONS = {"A": (0.0, 0.0), "B": (6.0, 0.0), "C": (3.0, 5.0)}

# 주문 한 건: PICKUP에서 상자를 싣고 DROPOFF에 내린다. 팔과 컨베이어, 팔레트는 이 두 스테이션 옆에 놓인다(scenario.py).
PICKUP, DROPOFF = "B", "C"

# 화재(firefighter.py): 로봇 하나에 불이 나면 Spot이 DOCK에서 출동한다. 불이 날 수 있는 로봇은 셋이다.
# amr: 운반 로봇(AMR), load_arm: PICKUP 스테이션의 팔, unload_arm: DROPOFF 스테이션의 팔
DOCK = (-1.5, 3.0)
FIRE_ROBOTS = ("amr", "load_arm", "unload_arm")
