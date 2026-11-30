"""스테이션 작업 연출 (sim.py가 불러 쓴다).

  싣는 스테이션: 팔이 컨베이어의 상자를 AMR에 싣는다.
  내리는 스테이션: 팔이 AMR의 상자를 내려 팔레트에 쌓는다.
AMR이 그 스테이션에 서 있으면 팔이 알아서 시작한다.

상자는 물리 없이 위치만 옮긴다(컨베이어 -> 팔 끝 -> AMR -> 팔레트). 놓치거나 떨어뜨릴 일이 없는 데모용 연출이다.
ROS 2: /cargo (std_msgs/String: empty | loading | loaded | unloading) 발행,
       /work_enable (std_msgs/Bool) 구독. True가 계속 들어올 때만 움직인다(stop_all이나 서버 종료 = 그 자리에서 정지).
"""

import math
import time

import isaacsim.core.experimental.utils.stage as stage_utils
import numpy as np
import rclpy
from isaacsim.core.experimental.prims import Articulation, RigidPrim
from isaacsim.core.experimental.utils.stage import is_stage_loading
from pxr import Gf, Usd, UsdGeom, UsdPhysics
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import Bool, String

from layout import DROPOFF, PICKUP, STATIONS

BOX_H = 0.25  # 상자(SM_CardBoxC_01)는 0.5 x 0.5 x 0.25 m, 원점은 바닥 중앙
BELT_TOP = 0.769  # 컨베이어 롤러 윗면 (에셋 실측)
DECK_TOP = 0.23  # AMR 윗면 (에셋 실측)
PALLET_TOP = 0.211  # 팔레트 윗면 (에셋 실측)
PEDESTAL = 0.9  # 팔 받침대 높이
TOOL = 0.2  # 흡착 툴 길이
LIFT = 0.35  # 집고 놓을 때 위로 띄우는 높이
SPEED = 0.5  # 툴 끝이 경로를 따라가는 속도 m/s
PARK_M = 0.3  # AMR이 스테이션 중심에서 이 안에 서 있어야 작업한다
DOWN = np.array((0.0, 0.0, -1.0))
GRAY = (0.2, 0.22, 0.25)

# AMR은 회전 중심이 앞쪽에 있어, 제자리에서 돌면 뒤쪽이 반경 1.1m를 쓸고 지나간다.
# 바닥에 닿는 것(받침대, 컨베이어, 팔레트)은 스테이션 중심에서 1.25m 밖에 둔다.
BX, BY = STATIONS[PICKUP]
CX, CY = STATIONS[DROPOFF]
CONVEYOR = (BX + 1.3, BY)  # 집는 쪽 끝. 여기서 +X로 2m 뻗는다
ARM_LOAD = (BX + 0.92, BY + 0.92)
ARM_UNLOAD = (CX, CY + 1.3)
PALLET = (CX + 1.2, CY + 1.6)
BELT_SLOTS = (0.3, 0.9, 1.5)  # 컨베이어 끝에서부터 상자가 줄 서는 자리(m)
FEEDER = 2.45  # 새 상자가 나오는 곳. 컨베이어 뒤 공급기 안이라 생겨나는 순간이 보이지 않는다
PALLET_SLOTS = [(-0.3, -0.25 + 0.5 * i, PALLET_TOP + BOX_H * layer) for layer in range(3) for i in range(2)]


def unit(v):
    return np.asarray(v, dtype=float) / np.linalg.norm(v)


def colored(geom, half_extent):
    geom.CreateExtentAttr([tuple(-h for h in half_extent), tuple(half_extent)])
    geom.CreateDisplayColorAttr([Gf.Vec3f(*GRAY)])
    return geom


def cylinder(stage, path, radius, height, pos, axis="Z"):
    c = UsdGeom.Cylinder.Define(stage, path)
    c.CreateAxisAttr(axis)
    c.CreateRadiusAttr(radius)
    c.CreateHeightAttr(height)
    half = [radius] * 3
    half["XYZ".index(axis)] = height / 2
    colored(c, half).AddTranslateOp().Set(Gf.Vec3d(*(float(v) for v in pos)))


def place(stage, path, usd, pos):
    """내가 움직일 Xform을 만들고 그 아래에 에셋을 참조로 건다(에셋 자체의 xformOp과 섞이지 않게)."""
    xform = UsdGeom.Xform.Define(stage, path)
    xform.AddTranslateOp().Set(Gf.Vec3d(*pos))
    stage_utils.add_reference_to_stage(usd, path + "/asset")
    return xform


def yaw_step(src, dst, t):
    """src에서 dst로 t(0..1)만큼 돌린 각. 상자가 정사각형이라 90도 단위로 가장 가까운 쪽으로 돈다."""
    quarter = math.pi / 2
    return src + ((dst - src + quarter / 2) % quarter - quarter / 2) * t


class Box:
    def __init__(self, stage, path, usd):
        self.prim = place(stage, path, usd, (0, 0, -10)).GetPrim()  # 안 쓰는 상자는 바닥 아래에 둔다
        ops = UsdGeom.Xformable(self.prim)
        self.translate, self.rotate = ops.GetOrderedXformOps()[0], ops.AddRotateZOp()
        self.yaw = 0.0

    def put(self, pos, yaw=None):
        self.translate.Set(Gf.Vec3d(float(pos[0]), float(pos[1]), float(pos[2])))
        if yaw is not None:
            self.yaw = yaw
            self.rotate.Set(math.degrees(yaw))


class Arm:
    """UR20 한 대. 툴 끝을 목표점으로, 툴 축을 아래로 향하게 하는 차분 IK(감쇠 최소제곱)로 움직인다."""

    def __init__(self, stage, assets, name, base, near, far):
        self.name, self.base = name, base
        self.root = f"/World/Cells/Arm{name}"
        place(stage, self.root, assets + "/Isaac/Robots/UniversalRobots/ur20/ur20.usd", (*base, PEDESTAL))
        cylinder(stage, f"/World/Cells/Pedestal{name}", 0.16, PEDESTAL, (*base, PEDESTAL / 2))
        # 쉬는 자리: 집는 곳과 놓는 곳의 가운데 방향으로 0.7m 앞, 높이 1.5m
        heading = unit(unit(np.subtract(near, base)) + unit(np.subtract(far, base)))
        self.home = np.array((*(np.array(base) + 0.7 * heading), 1.5))
        # 시작 관절각: 팔꿈치를 위로 접고 툴이 아래를 보는 자세. 이후에는 IK가 이 가지(branch)를 유지한다.
        self.targets = np.array((math.atan2(heading[1], heading[0]), -1.8, 2.0, -1.77, -1.57, 0.0))
        self.art = None

    def add_tool(self, stage):
        """손목 끝에 흡착 툴(원기둥)을 단다. 툴 축은 손목 2 -> 손목 3 방향이다."""
        link = stage.GetPrimAtPath(f"{self.root}/asset/wrist_3_link")
        cache = UsdGeom.XformCache()
        to_world = cache.GetLocalToWorldTransform(link)
        wrist_2 = cache.GetLocalToWorldTransform(stage.GetPrimAtPath(f"{self.root}/asset/wrist_2_link"))
        outward = to_world.ExtractTranslation() - wrist_2.ExtractTranslation()
        self.axis_local = np.array(to_world.GetInverse().TransformDir(outward).GetNormalized())
        axis = "XYZ"[int(np.argmax(np.abs(self.axis_local)))]
        cylinder(stage, f"{link.GetPath()}/tool", 0.035, TOOL, self.axis_local * TOOL / 2, axis)
        cylinder(stage, f"{link.GetPath()}/pad", 0.11, 0.03, self.axis_local * (TOOL - 0.015), axis)

    def connect(self):
        """Play 이후 한 번: 물리 뷰를 잡고 시작 자세로 옮긴다."""
        self.art = Articulation(self.root)
        self.wrist = RigidPrim(f"{self.root}/asset/wrist_3_link")
        self.row = int(self.art.get_link_indices("wrist_3_link").numpy()[0]) - 1  # 고정 베이스는 베이스 링크 행이 없다
        assert self.art.jacobian_matrix_shape[1:] == (6, 6), self.art.jacobian_matrix_shape
        self.art.set_dof_positions(self.targets[None])
        self.art.set_dof_position_targets(self.targets[None])

    def track(self, target):
        """툴 끝을 target 쪽으로 한 걸음 옮기고, 지금 툴 끝 위치를 돌려준다."""
        position, quat = self.wrist.get_world_poses()
        position, (w, x, y, z) = position.numpy()[0], quat.numpy()[0]
        rotation = np.array(
            (
                (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
                (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
                (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)),
            )
        )
        axis = rotation @ self.axis_local
        tip = position + axis * TOOL
        jac = self.art.get_jacobian_matrices().numpy()[0, self.row]  # 위 3행 선속도, 아래 3행 각속도 (월드 기준)
        rx, ry, rz = tip - position
        skew = np.array(((0, -rz, ry), (rz, 0, -rx), (-ry, rx, 0)))
        jac = np.vstack((jac[:3] - skew @ jac[3:], jac[3:]))  # 손목 원점이 아니라 툴 끝의 야코비안으로 옮긴다
        reach = target - tip
        reach *= min(1.0, 0.3 / (np.linalg.norm(reach) + 1e-9))
        # 각도 오차는 "툴 축을 아래로"만 맞춘다. 툴 축 둘레의 회전은 자유로 남겨 둔다.
        error = np.concatenate((reach, np.cross(axis, DOWN)))
        step = jac.T @ np.linalg.solve(jac @ jac.T + 0.05**2 * np.eye(6), error)
        joints = self.art.get_dof_positions().numpy()[0]
        # 목표를 실제 관절각에서 0.3rad 넘게 앞서가지 못하게 묶는다(닿지 않는 목표에서 목표만 불어나는 것 방지).
        self.targets = np.clip(self.targets + np.clip(0.3 * step, -0.04, 0.04), joints - 0.3, joints + 0.3)
        self.art.set_dof_position_targets(self.targets[None])
        return tip


class Cell:
    """팔 한 대가 하는 한 가지 옮기기(src -> dst).

    진행은 경로 위 거리 s 하나로 나타낸다. 상자가 어디 붙어 있는지도 s로 정해지므로,
    멈춤(s 고정)과 되감기(s 감소)가 상태를 따로 두지 않아도 맞게 동작한다.
    """

    def __init__(self, arm, station, ready, src, dst, take, give, untake, amr_is_src):
        self.arm, self.station = arm, station
        self.ready, self.src, self.dst = ready, src, dst  # 시작 조건, 집을 곳과 놓을 곳: (x, y, 상자 바닥 z, yaw)
        self.take, self.give, self.untake = take, give, untake
        self.amr_is_src = amr_is_src  # AMR에서 집는가(내리기), AMR에 놓는가(싣기)
        self.s = None  # None이면 쉬는 중
        self.box = None
        self.parked_s = 0.0

    def begin(self):
        (*a, self.src_yaw), (*b, self.dst_yaw) = self.src(), self.dst()
        a, b = np.array(a) + (0, 0, BOX_H), np.array(b) + (0, 0, BOX_H)  # 툴 끝이 닿는 곳은 상자 윗면
        up = np.array((0, 0, LIFT))
        self.points = [self.arm.home, a + up, a, a + up, b + up, b, b + up, self.arm.home]
        lengths = [np.linalg.norm(q - p) for p, q in zip(self.points, self.points[1:])]
        self.marks = np.concatenate(((0.0,), np.cumsum(lengths)))
        self.pick, self.picked_up, self.place, self.backed_off = self.marks[[2, 3, 5, 6]]
        self.s = 0.0

    def point(self):
        i = min(int(np.searchsorted(self.marks, self.s, side="right")) - 1, len(self.points) - 2)
        t = (self.s - self.marks[i]) / max(self.marks[i + 1] - self.marks[i], 1e-9)
        return self.points[i] + (self.points[i + 1] - self.points[i]) * t

    def busy(self):
        """AMR이 아직 자리를 지켜야 하는가(내리기: 집어 올릴 때까지, 싣기: 놓고 팔이 빠질 때까지)."""
        return self.s is not None and self.s < (self.picked_up if self.amr_is_src else self.backed_off)

    def step(self, dt, amr_xy, amr_stopped):
        parked = amr_stopped and math.dist(amr_xy, self.station) < PARK_M
        self.parked_s = self.parked_s + dt if parked else 0.0
        if self.s is None:
            self.arm.track(self.arm.home)
            if self.parked_s > 0.5 and self.ready():
                self.begin()
            return
        target = self.point()
        tip = self.arm.track(target)
        # AMR과의 주고받기(내리기: 집기, 싣기: 놓기)가 끝나기 전에 AMR이 떠나면 되감아서 상자를 제자리에 돌려놓는다.
        forward = parked or self.s >= (self.pick if self.amr_is_src else self.place)
        before = self.s
        if np.linalg.norm(tip - target) < 0.10:  # 팔이 따라온 만큼만 나아간다
            self.s = min(max(self.s + (SPEED if forward else -SPEED) * dt, 0.0), self.marks[-1])
        if before < self.pick <= self.s:
            self.box = self.take()
        elif self.s < self.pick <= before:
            self.untake(self.box)
            self.box = None
        if before < self.place <= self.s:
            self.give(self.box)
            self.box = None
        if self.box:
            turned = (self.s - self.pick) / (self.place - self.pick)
            self.box.put(tip - (0, 0, BOX_H), yaw_step(self.src_yaw, self.dst_yaw, turned))
        if self.s >= self.marks[-1] or (not forward and self.s <= 0.0):
            self.s = None


class Scenario:
    def __init__(self, stage, assets, app):
        """팔, 받침대, 컨베이어, 공급기, 팔레트, 상자를 놓는다. Play 전에 부른다."""
        props = assets + "/Isaac/Environments/Simple_Warehouse/Props/"
        place(stage, "/World/Cells/Conveyor", assets + "/Isaac/Props/Conveyors/ConveyorBelt_A05.usd", (*CONVEYOR, 0))
        place(stage, "/World/Cells/Pallet", props + "SM_PaletteA_01.usd", (*PALLET, 0))
        feeder = colored(UsdGeom.Cube.Define(stage, "/World/Cells/Feeder"), (0.5, 0.5, 0.5))
        feeder.AddTranslateOp().Set(Gf.Vec3d(CONVEYOR[0] + FEEDER, CONVEYOR[1], 0.65))
        feeder.AddScaleOp().Set(Gf.Vec3f(0.9, 1.1, 1.3))
        self.free = [Box(stage, f"/World/Boxes/box_{i}", props + "SM_CardBoxC_01.usd") for i in range(12)]
        pick_xy = (CONVEYOR[0] + BELT_SLOTS[0], CONVEYOR[1])
        load = Arm(stage, assets, "Load", ARM_LOAD, pick_xy, (BX, BY))
        unload = Arm(stage, assets, "Unload", ARM_UNLOAD, (CX, CY), np.add(PALLET, PALLET_SLOTS[0][:2]))
        app.update()
        while is_stage_loading():
            app.update()
        for box in self.free:  # 상자 에셋의 충돌체를 끈다. 켜 두면 AMR 위에 놓일 때 AMR을 밀어낸다.
            for prim in Usd.PrimRange(box.prim):
                if prim.HasAPI(UsdPhysics.CollisionAPI):
                    UsdPhysics.CollisionAPI(prim).CreateCollisionEnabledAttr(False)
        for arm in (load, unload):
            arm.add_tool(stage)

        self.belt = [[self.free.pop(), slot] for slot in BELT_SLOTS]  # [상자, 컨베이어 끝에서의 거리], 앞에서부터
        for box, slot in self.belt:
            box.put((CONVEYOR[0] + slot, CONVEYOR[1], BELT_TOP), 0.0)
        self.carried = None  # (상자, AMR 기준 yaw)
        self.stacked = []
        self.amr = None
        self.paused = set()  # 불이 난 동안 멈출 팔 이름("Load", "Unload"). firefighter.py가 채운다
        self.cells = [
            Cell(
                load,
                (BX, BY),
                ready=lambda: self.carried is None and self.belt and self.belt[0][1] <= BELT_SLOTS[0],
                src=lambda: (*pick_xy, BELT_TOP, 0.0),
                dst=lambda: (*self.amr_pose[:2], DECK_TOP, self.amr_pose[2]),
                take=lambda: self.belt.pop(0)[0],
                untake=lambda box: self.belt.insert(0, [box, BELT_SLOTS[0]]),
                give=self.load_amr,
                amr_is_src=False,
            ),
            Cell(
                unload,
                (CX, CY),
                ready=lambda: self.carried is not None,
                src=lambda: (*self.amr_pose[:2], DECK_TOP, self.carried[0].yaw),
                dst=self.next_slot,
                take=self.unload_amr,
                untake=None,  # 집은 뒤에는 되감지 않는다
                give=self.stacked.append,
                amr_is_src=True,
            ),
        ]

        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)  # 시그널은 Kit이 받는다
        self.node = rclpy.create_node("factory_sim")
        self.cargo_pub = self.node.create_publisher(String, "/cargo", 10)
        # 큐 깊이 1: 프레임마다 가장 최근 값 하나만 본다. 쌓아 두면 프레임이 낮을 때 정지가 늦게 먹힌다.
        self.node.create_subscription(Bool, "/work_enable", self.on_enable, 1)
        self.enable, self.enable_time, self.frame = False, float("-inf"), 0

    def on_enable(self, msg):
        self.enable, self.enable_time = msg.data, time.monotonic()

    def enabled(self):
        """서버의 작업 허가가 지금 살아 있는가. 끊기면(stop_all, 서버 종료) 팔, 컨베이어, 소방 로봇이 선다."""
        return self.enable and time.monotonic() - self.enable_time <= 0.5

    def load_amr(self, box):
        self.carried = (box, box.yaw - self.amr_pose[2])

    def unload_amr(self):
        box, self.carried = self.carried[0], None
        return box

    def next_slot(self):
        if len(self.stacked) == len(PALLET_SLOTS):  # 팔레트가 차면 비운다(지게차가 가져간 셈)
            for box in self.stacked:
                box.put((0, 0, -10))
            self.free += self.stacked
            self.stacked.clear()
        x, y, z = PALLET_SLOTS[len(self.stacked)]
        return PALLET[0] + x, PALLET[1] + y, z, 0.0

    def cargo(self):
        load, unload = self.cells
        return "loading" if load.busy() else "unloading" if unload.busy() else "loaded" if self.carried else "empty"

    def step(self, dt):
        """프레임마다 한 번. dt는 시뮬레이션 시간이다."""
        if self.amr is None:
            self.amr = RigidPrim("/World/Robot/chassis")
            for cell in self.cells:
                cell.arm.connect()
        rclpy.spin_once(self.node, timeout_sec=0)
        self.frame += 1
        if self.frame % 6 == 0:
            self.cargo_pub.publish(String(data=self.cargo()))
        if not self.enabled():
            return  # 허가가 끊기면 팔도 컨베이어도 그 자리에서 선다

        position, quat = self.amr.get_world_poses()
        (x, y, _), (qw, qx, qy, qz) = position.numpy()[0], quat.numpy()[0]
        self.amr_pose = (x, y, math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz)))
        linear, angular = self.amr.get_velocities()
        stopped = np.linalg.norm(linear.numpy()[0]) < 0.03 and abs(angular.numpy()[0][2]) < 0.05

        # 컨베이어: 상자가 앞자리부터 채워지도록 흘러오고, 자리가 나면 공급기에서 새 상자가 나온다.
        if len(self.belt) < len(BELT_SLOTS) and self.free and (not self.belt or self.belt[-1][1] < FEEDER - 0.6):
            self.belt.append([self.free.pop(), FEEDER])
        for item, slot in zip(self.belt, BELT_SLOTS):
            if item[1] > slot:
                item[1] = max(slot, item[1] - 0.3 * dt)
                item[0].put((CONVEYOR[0] + item[1], CONVEYOR[1], BELT_TOP), 0.0)
        for cell in self.cells:
            if cell.arm.name not in self.paused:  # 멈춘 팔은 관절 목표를 그대로 두어 그 자세로 선다
                cell.step(dt, (x, y), stopped)
        if self.carried:
            self.carried[0].put((x, y, DECK_TOP), self.amr_pose[2] + self.carried[1])
