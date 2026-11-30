"""공장 씬 (Isaac Sim 6.2): 작은 창고 + AMR(iw.hub) 1대 + 스테이션 A·B·C 표식 + 싣고 내리는 팔(scenario.py)
+ 화재와 소방 로봇 Spot(firefighter.py, --no-fire로 끈다).

ROS 2: /cmd_vel (geometry_msgs/Twist) 구독, /odom (nav_msgs/Odometry) 발행. 토픽은 Play 중에만 살아 있다.
실행: ROS 2 Jazzy가 source된 셸에서  ~/isaacsim62_env/bin/python sim.py
"""

import argparse
import time
from pathlib import Path

from isaacsim import SimulationApp

parser = argparse.ArgumentParser()
parser.add_argument("--headless", action="store_true")
parser.add_argument("--capture", type=Path, help="5초마다 뷰포트를 이 PNG로 덮어쓴다(확인용)")
parser.add_argument("--eye", type=float, nargs=3, default=[3.0, -11.0, 6.0], help="카메라 위치 x y z (천장 조명보다 낮게)")
parser.add_argument("--target", type=float, nargs=3, default=[3.0, 2.0, 0.0], help="카메라가 보는 점 x y z")
parser.add_argument("--no-fire", action="store_true", help="화재와 Spot을 빼고 원래 씬(물리 1/60초, fps 70~100)으로 돈다")
args, _ = parser.parse_known_args()

app = SimulationApp({"headless": args.headless, "width": 1280, "height": 720})

# Kit이 뜬 뒤에만 임포트할 수 있다.
import isaacsim.core.experimental.utils.app as app_utils  # noqa: E402
import isaacsim.core.experimental.utils.stage as stage_utils  # noqa: E402
import numpy as np  # noqa: E402
import omni.graph.core as og  # noqa: E402
import omni.timeline  # noqa: E402
import omni.usd  # noqa: E402
from isaacsim.core.experimental.utils.stage import is_stage_loading  # noqa: E402
from isaacsim.core.rendering_manager import ViewportManager  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.storage.native import get_assets_root_path  # noqa: E402
from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport  # noqa: E402
from pxr import Gf, UsdGeom  # noqa: E402

from layout import STATIONS  # noqa: E402

FIRE = not args.no_fire
for ext in ("isaacsim.ros2.bridge",) + (("omni.flowusd", "isaacsim.robot.policy.examples") if FIRE else ()):
    app_utils.enable_extension(ext)
app.update()
from scenario import Scenario  # noqa: E402  (rclpy를 쓰므로 브리지가 켜진 뒤에 임포트한다)

if FIRE:
    from firefighter import Firefighter  # noqa: E402

DT = 1.0 / 60.0

assets = get_assets_root_path()
assert assets, "Isaac Sim 에셋 루트를 찾지 못했습니다(인터넷 연결 확인)"
stage_utils.add_reference_to_stage(assets + "/Isaac/Environments/Simple_Warehouse/warehouse.usd", "/World/Warehouse")
# cmd_vel 구동과 오도메트리 그래프가 미리 배선된 로봇. 월드 원점에서 +X를 보고 시작한다(layout.py 참고).
stage_utils.add_reference_to_stage(assets + "/Isaac/Samples/ROS2/Robots/iw_hub_ROS.usd", "/World/Robot")
app.update()
while is_stage_loading():
    app.update()

stage = omni.usd.get_context().get_stage()
# 카메라·라이다 퍼블리셔는 렌더 프로덕트를 만들어 무겁다. 이 데모는 쓰지 않으므로 끈다.
for graph in ("front_hawk", "ros_lidars"):
    stage.GetPrimAtPath(f"/World/Robot/{graph}").SetActive(False)
# 에셋 기본값은 chassis/odom. 실제 AMR과 같은 표준 이름으로 맞춘다.
og.Controller.set(
    og.Controller.attribute("/World/Robot/transform_tree_odometry/ros2_publish_odometry.inputs:topicName"), "odom"
)

# 스테이션 바닥 표식. 충돌체가 없어 로봇이 그대로 밟고 지나간다.
COLORS = {"A": (0.9, 0.15, 0.1), "B": (0.1, 0.75, 0.2), "C": (0.1, 0.4, 0.95)}
for name, (x, y) in STATIONS.items():
    disc = UsdGeom.Cylinder.Define(stage, f"/World/Stations/{name}")
    disc.CreateAxisAttr("Z")
    disc.CreateRadiusAttr(0.7)
    disc.CreateHeightAttr(0.02)
    disc.CreateExtentAttr([(-0.7, -0.7, -0.01), (0.7, 0.7, 0.01)])
    disc.CreateDisplayColorAttr([Gf.Vec3f(*COLORS[name])])
    disc.AddTranslateOp().Set(Gf.Vec3d(x, y, 0.01))

scenario = Scenario(stage, assets, app)  # 팔, 컨베이어, 팔레트, 상자
fire = Firefighter(stage, scenario) if FIRE else None
app.update()
while is_stage_loading():
    app.update()

ViewportManager.set_camera_view("/OmniverseKit_Persp", eye=np.array(args.eye), target=np.array(args.target))
# 화면은 프레임마다 DT만큼 시간이 가고, 물리는 그 안에서 physics_dt로 잘게 나눠 돈다.
SimulationManager.setup_simulation(dt=fire.physics_dt if fire else DT, device="cpu")
app_utils.play()
app.update()
print("[SIM] READY", flush=True)

timeline = omni.timeline.get_timeline_interface()
frames, t0 = 0, time.time()
while app.is_running():
    app.update()
    if not timeline.is_playing():
        continue  # 창의 정지·일시정지를 누르면 물리 뷰가 비워진다. 다시 재생할 때까지 아무것도 읽지 않는다
    scenario.step(DT)
    if fire:
        fire.step(DT)
    frames += 1
    if time.time() - t0 >= 5.0:
        print(f"[SIM] fps={frames / (time.time() - t0):.0f}", flush=True)
        frames, t0 = 0, time.time()
        if args.capture:
            capture_viewport_to_file(get_active_viewport(), str(args.capture))

app_utils.stop()
app.close()
