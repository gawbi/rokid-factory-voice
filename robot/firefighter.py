"""화재 연출 (sim.py가 불러 쓴다). 버튼으로 로봇 하나에 불을 내면 Spot이 소화기를 메고 출동해 끄고 돌아온다.

  불 내기: Isaac Sim 창의 "Fire" 패널 버튼, 또는 /fire_alarm (std_msgs/String, 데이터 "amr"|"load_arm"|"unload_arm")
  알리기:  /fire (std_msgs/String) 발행. "none" 또는 "<로봇>:<단계>", 단계는 waiting -> dispatched -> spraying -> returning
  출동:    불이 나면 Spot은 waiting 단계에서 사람의 승인을 기다린다. /fire_dispatch (std_msgs/String, 내용 무관)나
           패널의 "Dispatch fire robot" 버튼이 오면 출동한다.
  불난 로봇: 팔은 불이 꺼질 때까지 그 자세로 멈춘다. AMR이 불타면 두 팔이 다 멈추고, AMR은 서버가 세운다.
  정지:    scenario의 작업 허가가 끊기면(stop_all) Spot도 그 자리에 선다. 불은 계속 탄다.

Spot의 걷기 정책은 물리 주기 1/500초를 요구한다. 그래서 이 모듈을 켜면 씬 전체가 그 주기로 돈다(fps가 약 40으로 내려간다).
"""

import math

import numpy as np
import omni.kit.commands
import omni.ui as ui
from isaacsim.core.experimental.prims import RigidPrim
from isaacsim.core.simulation_manager import SimulationManager
from isaacsim.core.simulation_manager.impl.isaac_events import IsaacEvents
from isaacsim.robot.policy.examples import RobotPolicyRunner, get_spot_spec
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade
from std_msgs.msg import String

from layout import DOCK, DROPOFF, FIRE_ROBOTS, PICKUP
from scenario import ARM_LOAD, ARM_UNLOAD, PEDESTAL

BUTTONS = {"amr": "AMR", "load_arm": f"Arm {PICKUP}", "unload_arm": f"Arm {DROPOFF}"}
# 불이 난 동안 멈출 팔. AMR이 불타면 그 위로 상자를 싣거나 내리지 않게 둘 다 멈춘다.
PAUSE = {"amr": {"Load", "Unload"}, "load_arm": {"Load"}, "unload_arm": {"Unload"}}
BURNING = ("waiting", "dispatched", "spraying")

APPROACH_M = 1.2  # 불 중심에서 이만큼 떨어져 멈추고 분사한다
SPRAY_S = 6.0  # 분사 시간(시뮬레이션 시간). 이 동안 불의 연료를 0으로 줄인다
ARRIVE_M = 0.25
FACE_RAD = 0.1
MAX_V = 1.0  # Spot 정책이 학습한 범위 안
MAX_W = 1.0
FIRE_K = 0.03  # Flow 불 프리셋은 cm 단위다. 길이 1(cm)을 0.03m로 환산해 반지름 30cm 불로 쓴다(측정으로 고른 값)


def drive(x, y, yaw, gx, gy, face_yaw):
    """Spot 몸 기준 명령 [vx, vy, wz]. 목표점에 닿으면 face_yaw로 돈다. 다 됐으면 None."""
    dist = math.hypot(gx - x, gy - y)
    heading = math.atan2(gy - y, gx - x) if dist >= ARRIVE_M else face_yaw
    err = math.atan2(math.sin(heading - yaw), math.cos(heading - yaw))
    if dist < ARRIVE_M and abs(err) < FACE_RAD:
        return None
    v = min(MAX_V, dist) * max(0.0, math.cos(err)) if dist >= ARRIVE_M else 0.0
    return v, 0.0, max(-MAX_W, min(MAX_W, 2.0 * err))


def box(stage, path, size, pos, color, axis="X"):
    """소화기 몸통과 노즐용 원기둥(충돌체 없음)."""
    c = UsdGeom.Cylinder.Define(stage, path)
    radius, height = size
    c.CreateAxisAttr(axis)
    c.CreateRadiusAttr(radius)
    c.CreateHeightAttr(height)
    half = [radius] * 3
    half["XYZ".index(axis)] = height / 2
    c.CreateExtentAttr([tuple(-h for h in half), tuple(half)])
    c.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    c.AddTranslateOp().Set(Gf.Vec3d(*pos))


class Firefighter:
    def __init__(self, stage, scenario):
        """Spot, 소화기, 분사 원뿔, 불, 버튼 패널을 만든다. Play 전에 부른다."""
        self.stage, self.scenario = stage, scenario
        self.spot = RobotPolicyRunner(get_spot_spec(), prim_path="/World/Spot", position=(*DOCK, 0.7))
        self.spot.spawn()
        self.physics_dt = self.spot.physics_dt

        # 소화기는 몸통 위에, 노즐은 앞쪽에 붙인다(Spot 몸 좌표: +X 앞, +Z 위).
        box(stage, "/World/Spot/body/extinguisher", (0.09, 0.5), (-0.1, 0.0, 0.2), (0.8, 0.05, 0.05))
        box(stage, "/World/Spot/body/nozzle", (0.025, 0.25), (0.3, 0.0, 0.2), (0.1, 0.1, 0.1))
        # 분사: 노즐에서 앞으로 퍼지는 반투명 흰 원뿔. 분사할 때만 보인다.
        cone = UsdGeom.Cone.Define(stage, "/World/Spot/body/spray")
        cone.CreateAxisAttr("X")
        cone.CreateRadiusAttr(0.35)
        cone.CreateHeightAttr(1.0)
        cone.CreateExtentAttr([(-0.5, -0.35, -0.35), (0.5, 0.35, 0.35)])
        cone.AddTranslateOp().Set(Gf.Vec3d(0.92, 0.0, 0.1))
        cone.AddRotateZOp().Set(180.0)  # 원뿔의 뾰족한 끝(+X)이 노즐 쪽을 보게 뒤집는다
        material = UsdShade.Material.Define(stage, "/World/Looks/Spray")
        shader = UsdShade.Shader.Define(stage, "/World/Looks/Spray/Shader")
        shader.CreateIdAttr("UsdPreviewSurface")
        shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0.95, 0.97, 1.0))
        shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(0.35)
        material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
        UsdShade.MaterialBindingAPI.Apply(cone.GetPrim()).Bind(material)
        self.spray = cone
        self.spray.MakeInvisible()

        omni.kit.commands.execute("FlowCreatePresets", preset_name="Fire", paths=["/World/Fire"], create_copy=True)
        prims = list(Usd.PrimRange(stage.GetPrimAtPath("/World/Fire")))
        self.emitter = next(p for p in prims if "Emitter" in p.GetTypeName())
        self.emitter.GetAttribute("radius").Set(10 * FIRE_K)
        next(p for p in prims if p.GetTypeName() == "FlowSimulate").GetAttribute("densityCellSize").Set(0.5 * FIRE_K)
        advection = next(p for p in prims if p.GetTypeName() == "FlowAdvectionCombustionParams")
        advection.GetAttribute("gravity").Set(Gf.Vec3f(0, 0, -100 * FIRE_K))
        for p in prims:  # 빛이 막히는 정도(길이당)도 같은 비율로 환산한다
            attr = p.GetAttribute("attenuation")
            if attr and attr.Get() is not None:
                attr.Set(attr.Get() / FIRE_K)
        self.fuel = self.emitter.GetAttribute("fuel").Get()
        self.emitter.GetAttribute("enabled").Set(False)

        self.target = None  # 불이 난 로봇(FIRE_ROBOTS 중 하나)
        self.amr = None  # AMR 몸통. Play 이후에 잡는다
        self.phase = None  # waiting | dispatched | spraying | returning
        self.sprayed = 0.0
        self.command = np.zeros(3, dtype=np.float32)
        self.ready = False
        self.frame = 0
        self.pub = scenario.node.create_publisher(String, "/fire", 10)
        scenario.node.create_subscription(String, "/fire_alarm", lambda msg: self.ignite(msg.data.strip()), 10)
        scenario.node.create_subscription(String, "/fire_dispatch", lambda msg: self.dispatch(), 10)

        self.window = ui.Window("Fire", width=260, height=160)
        with self.window.frame:
            with ui.VStack(spacing=6):
                self.label = ui.Label("No fire", height=24)
                with ui.HStack(spacing=6):
                    for name, label in BUTTONS.items():
                        ui.Button(f"Fire: {label}", clicked_fn=lambda n=name: self.ignite(n))
                ui.Button("Dispatch fire robot", clicked_fn=self.dispatch)  # 음성 승인이 안 될 때 운영자가 누른다

    def fire_point(self, target):
        """불의 발생원 위치. 발생원을 몸체 안에 묻어 두면 불꽃이 몸체 위로만 보인다."""
        if target == "amr":
            x, y, _ = self.amr.get_world_poses()[0].numpy()[0]
            return float(x), float(y), 0.05  # USD(Gf)는 numpy 실수를 받지 않는다
        ax, ay = ARM_LOAD if target == "load_arm" else ARM_UNLOAD
        return ax, ay, PEDESTAL - 0.15  # 받침대 꼭대기, 팔 밑동에서 탄다

    def ignite(self, target):
        """버튼이나 /fire_alarm이 부른다. 이미 불이 났으면 무시한다(불은 한 번에 하나)."""
        if target not in FIRE_ROBOTS or self.target is not None or not self.ready:
            return
        self.emitter.GetAttribute("position").Set(Gf.Vec3f(*self.fire_point(target)))
        self.emitter.GetAttribute("radius").Set(10 * FIRE_K if target == "amr" else 8 * FIRE_K)
        self.emitter.GetAttribute("fuel").Set(self.fuel)
        self.emitter.GetAttribute("enabled").Set(True)
        self.target, self.phase, self.sprayed = target, "waiting", 0.0  # Spot은 승인이 올 때까지 대기 위치에 있는다

    def dispatch(self):
        """사람의 출동 승인(/fire_dispatch나 패널 버튼). 승인을 기다리는 불이 있을 때만 듣는다."""
        if self.phase == "waiting":
            self.phase = "dispatched"

    def on_physics_step(self, dt, _context):
        self.spot.step(dt, self.command)

    def step(self, dt):
        """프레임마다 한 번. dt는 시뮬레이션 시간이다."""
        if not self.ready:  # Play 이후 첫 프레임: 정책을 붙이고 물리 콜백을 건다
            self.spot.initialize()
            self.spot.articulation.reset_to_default_state()
            SimulationManager.register_callback(self.on_physics_step, IsaacEvents.POST_PHYSICS_STEP)
            self.amr = RigidPrim("/World/Robot/chassis")
            self.ready = True
            return
        self.frame += 1
        if self.frame % 6 == 0:
            self.pub.publish(String(data=f"{self.target}:{self.phase}" if self.target else "none"))
            self.label.text = f"Fire: {BUTTONS[self.target]} ({self.phase})" if self.target else "No fire"
        burning = self.target is not None and self.phase in BURNING
        self.scenario.paused = PAUSE[self.target] if burning else set()
        if burning and self.target == "amr":  # 서버가 세우기 전 잠깐 밀린 만큼 불도 따라간다
            self.emitter.GetAttribute("position").Set(Gf.Vec3f(*self.fire_point("amr")))

        if not self.scenario.enabled():
            self.command[:] = 0
            self.spray.MakeInvisible()
            return

        position, quat = self.spot.articulation.get_world_poses()
        (x, y, _), (qw, qx, qy, qz) = position.numpy()[0], quat.numpy()[0]
        yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))

        if self.phase == "spraying":
            self.command[:] = 0
            self.spray.MakeVisible()
            self.sprayed += dt
            self.emitter.GetAttribute("fuel").Set(self.fuel * max(0.0, 1.0 - self.sprayed / SPRAY_S))
            if self.sprayed >= SPRAY_S:
                self.emitter.GetAttribute("enabled").Set(False)  # 남은 불꽃은 Flow가 식히며 사라지게 둔다
                self.spray.MakeInvisible()
                self.phase = "returning"
            return

        if self.phase == "dispatched":
            fx, fy, _ = self.fire_point(self.target)
            away = math.atan2(DOCK[1] - fy, DOCK[0] - fx)  # 대기 위치 쪽에서 다가가 불 앞에 선다
            goal, face = (fx + APPROACH_M * math.cos(away), fy + APPROACH_M * math.sin(away)), away + math.pi
        else:
            goal, face = DOCK, 0.0
        cmd = drive(x, y, yaw, *goal, face)
        self.command[:] = cmd or (0.0, 0.0, 0.0)
        if cmd is None and self.phase == "dispatched":
            self.phase = "spraying"
        elif cmd is None and self.phase == "returning":
            self.target = self.phase = None
