# 음성 → 공장 로봇 백엔드

Agora 대화형 AI가 호출하는 MCP 서버. 고수준 명령을 ROS 2로 옮겨 Isaac Sim 속 공장을 움직인다.

```
Agora 클라우드 ─HTTPS─▶ ngrok ─▶ server.py (MCP 도구 6개)
                                   │ /cmd_vel, /work_enable ▼   ▲ /odom, /cargo
                                 sim.py (Isaac Sim 6.2: 창고 + AMR + 스테이션 A·B·C + 팔 2대)
```

환경: Ubuntu 24.04, Isaac Sim 6.2.0(`~/isaacsim62_env`), ROS 2 Jazzy, `mcp` 1.x.

## 장면

- **B 스테이션**: 공급기에서 상자가 컨베이어로 흘러나온다. AMR이 B에 서면 팔이 상자를 집어 AMR에 싣는다.
- **C 스테이션**: AMR이 상자를 싣고 C에 서면 다른 팔이 내려서 팔레트에 쌓는다. 팔레트가 차면(6개) 비워진다.
- **주문 한 건**(`start_order`): AMR이 B로 가서 싣고, C로 가서 내리는 것까지 알아서 한다.

팔은 AMR이 그 스테이션에 서 있기만 하면 일한다. 그래서 `move_robot("B")`로 보내도 상자가 실린다.

- **로봇 화재**: Isaac Sim 창의 `Fire` 패널에서 `Fire: AMR`, `Fire: Arm B`, `Fire: Arm C` 중 하나를 누르면 그 로봇에 불이 난다. 소화기를 멘 Spot은 사람의 승인을 기다린다. 승인이 오면 대기 위치에서 출동해 분사하고, 불이 꺼지면 돌아온다. 불은 한 번에 하나다.
  - 승인하는 길은 셋이다: 음성("출동시켜", "Yes, send it" → `dispatch_fire_robot`), 안경 다리 누르기(앱이 같은 도구를 부른다), `Fire` 패널의 `Dispatch fire robot` 버튼. 터미널에서는 `./call.sh dispatch_fire_robot`.
  - 팔에 불이 붙어 있는 동안 그 스테이션으로 가는 `move_robot`과 `start_order`는 거절된다.
  - AMR에 불이 나면 AMR이 그 자리에 서고 주문이 취소된다. 불이 꺼질 때까지 `move_robot`, `start_order`는 거절된다.
  - 팔에 불이 나면 그 팔만 그 자세로 멈췄다가 불이 꺼지면 하던 일을 이어서 한다.
  - 터미널에서 같은 일을 하려면: `ros2 topic pub --once /fire_alarm std_msgs/msg/String "{data: amr}"` (`load_arm`, `unload_arm`)
  - 화재는 맥북에 두 길로 간다. `/status`의 `fire`(HUD), 그리고 MCP 응답이다. 불이 난 동안에는 어떤 도구를 불러도 응답 끝에 화재 문장이 붙어서, 상황을 묻지 않아도 에이전트가 알게 된다. 음성 도구의 이름과 인자는 그대로다.
  - Spot의 걷기 정책이 물리 주기 1/500초를 요구해서 씬 전체가 느려진다(fps 32\~40, 주문 한 건 약 50초). `--no-fire`로 끄면 원래 씬(fps 70\~100, 주문 26\~29초)으로 돈다.

## 처음 한 번

ngrok 무료 계정을 만들고 authtoken을 등록한다(주소가 재시작해도 바뀌지 않는다).

```bash
ngrok config add-authtoken <대시보드의 토큰>
uv pip install --python .venv/bin/python 'agora-agents>=2.10'   # 안경 말하기 시작 도우미용 (2.16.0에서 확인)
```

## 실행

```bash
./run.sh                # ngrok → Isaac Sim → MCP 서버. 공개 주소를 출력한다
NO_TUNNEL=1 ./run.sh    # 터널 없이 이 노트북 안에서만
./run.sh --eye 3.2 -3.6 2.8 --target 6.9 0.3 0.7   # 카메라를 B 스테이션 가까이로 (인자는 sim.py로 넘어간다)
./run.sh --no-fire      # 화재와 Spot 없이 (더 빠르다)
```

Ctrl-C 한 번, 또는 Isaac Sim 창을 닫으면 전부 꺼진다. 켜 둔 동안 전원 프로파일을 `performance`로 올리고 끌 때 되돌린다.

## 도구

| 도구 | 인자 | 응답 예 |
|---|---|---|
| `get_factory_status()` | | 로봇은 상자를 싣고 C 스테이션으로 이동 중입니다. B 스테이션에 정체 상황이 발생했습니다. |
| `move_robot(station)` | `A` `B` `C` | B 스테이션으로 출발했습니다. (이동은 뒤에서 계속된다. 진행 중인 주문은 취소된다) |
| `start_order()` | | 주문을 접수했습니다. 로봇이 B 스테이션에서 상자를 싣고 C 스테이션으로 나릅니다. |
| `stop_all()` | | 모든 로봇을 정지시켰습니다. (AMR과 팔, 컨베이어가 그 자리에서 선다. 주문은 취소된다) |
| `dispatch_fire_robot()` | | 소방 로봇을 출동시켰습니다. (승인을 기다리는 불이 없으면 "지금은 화재가 없습니다."나 지금 단계 문장으로 답한다) |
| `set_incident(station, kind)` | `A` `B` `C`, `정체` `고장` `정상` | B 스테이션에 정체 상황을 표시했습니다. (`정상`은 해제) |

`stop_all` 뒤에는 `move_robot`이나 `start_order`를 부르면 다시 움직인다. 멈춘 팔은 하던 동작을 이어서 한다.

## 안경 HUD용 상태: `GET /status`

MCP 도구와 같은 주소와 토큰을 쓰는 읽기 전용 JSON이다. 브라우저에서 부를 수 있도록 CORS를 열어 두었다.

```json
{"fire": {"robot": "load_arm", "name": "B 스테이션 로봇 팔", "phase": "spraying"}, "connected": true, "robot_at": "B",
 "moving": false, "target": null, "cargo": "loading", "order": "pickup", "halted": false, "incidents": {},
 "summary": "소방 로봇이 B 스테이션 로봇 팔의 불을 끄고 있습니다. B 스테이션에서 로봇 팔이 상자를 싣고 있습니다.", "version": "..."}
```

`fire`는 불이 없으면 `null`이다. `robot`은 `amr`, `load_arm`, `unload_arm` 중 하나이고, `phase`는 `waiting`(승인 대기) → `dispatched`(출동) → `spraying`(분사) → `returning`(불 꺼짐, 복귀) 순으로 바뀐다.

`talk`는 안경 자막이다. 이 서버의 `/startAgent`로 켠 대화가 있으면 `{"user": 사용자의 마지막 문장, "agent": 에이전트의 마지막 문장}`이고, 없으면 `null`이다. 대화가 켜져 있는 동안 1초마다 Agora 대화 기록을 읽어 채우며(말이 끝나고 1\~3초 뒤), 바뀌면 `version`도 바뀐다.

- `GET /status?since=<version>`은 상태가 바뀌거나 25초가 지날 때까지 기다렸다가 답한다. 받은 `version`을 다음 요청에 넣어 반복하면 변화가 있을 때만 요청이 생긴다.
- ngrok 무료 플랜은 월 20,000요청이다. 1초 폴링이면 약 5시간 반에 바닥나고, 그러면 같은 터널의 음성 도구도 막힐 수 있다. HUD는 롱폴링으로 읽는다.
- 브라우저에서 부를 때는 `ngrok-skip-browser-warning` 헤더를 붙인다. 없으면 ngrok 경고 페이지가 온다.

## 안경에서 말하기: 시작 도우미

안경 앱(`agora-aiui-sdk` 직접 연결)은 이 서버의 공개 주소로 Agora 대화를 시작한다. 요청과 응답 모양은 맥북 `agent/server/src/server.py`와 같고, 다른 경로와 똑같이 Bearer 토큰이 필요하다(Agora 요금을 쓴다).

| 경로 | 하는 일 |
|---|---|
| `POST /whip_credentials` | 새 채널 이름, 사용자 계정(문자열), 에이전트 계정, 10분짜리 WHIP 토큰 |
| `POST /startAgent` | `{"channelName", "rtcUid", "userUid", "stringUid": true, "language"}`로 그 채널에 에이전트를 켠다. `language`는 `en`(기본), `zh`, `ko`이고 화재 알림도 그 언어로 말한다 |
| `POST /stopAgent` | `{"agentId"}`로 끈다 |

- `.env`에 `AGORA_APP_ID`, `AGORA_APP_CERTIFICATE`가 있어야 한다. 없어도 로봇 도구는 그대로 돈다.
- 에이전트는 Agora 관리형 LLM·음성인식(`ko-KR`)·음성합성을 쓰고, 도구는 이 서버의 `/mcp`를 부른다.
- 이 서버가 켠 대화에는 화재가 나는 순간(출동할지 묻는다)과 꺼지는 순간 에이전트가 먼저 말한다(Agora speak). 맥북 브라우저로 켠 대화에는 맥북이 같은 일을 한다.
- `whip.py`, `agent.py`, `mcp_config.py`는 맥북 `agent/server/src/`의 사본이다(`ca2a63f`). 고칠 때는 맥북 쪽과 함께 고친다.

## 터미널에서 확인

```bash
./call.sh get_factory_status
./call.sh start_order
./call.sh move_robot '{"station":"B"}'
./call.sh stop_all
./call.sh set_incident '{"station":"B","kind":"정체"}'
URL=https://<공개 주소>/mcp ./call.sh start_order      # 공개 주소로
.venv/bin/python test_controller.py                    # 제어·주문 로직만 (ROS가 source된 셸)
```

## 맥북(Agora)에 넘길 것

공개 주소와 `.env`의 `MCP_TOKEN`. Agora 에이전트 시작 요청의 `properties`에 아래를 넣는다(Agora 문서 기준).

```json
"llm": {
  "mcp_servers": [{
    "name": "factory",
    "endpoint": "https://<공개 주소>/mcp",
    "transport": "streamable_http",
    "headers": { "Authorization": "Bearer <MCP_TOKEN>" },
    "timeout_ms": 5000
  }]
},
"advanced_features": { "enable_tools": true }
```

- `name`은 영문과 숫자만 된다.
- Agora는 에이전트를 시작할 때 도구 목록을 가져간다. `./run.sh`를 먼저 켠다.
- `enable_tools`가 빠지면 오류 없이 도구가 호출되지 않는다.
- 도구가 여섯 개가 됐다. `allowed_tools`로 도구를 골라 쓰고 있다면 `start_order`와 `dispatch_fire_robot`을 추가한다. 기존 도구의 이름과 인자는 그대로다.
- 맥북의 Agora 예제 앱이 같은 ngrok 계정으로 터널을 띄우면 주소를 빼앗긴다(아래 표의 `ERR_NGROK_334`).

## 파일

| 파일 | 역할 |
|---|---|
| `layout.py` | 스테이션 좌표와, 어느 스테이션에서 싣고 내리는지. sim과 server가 함께 쓴다 |
| `sim.py` | Isaac Sim 씬. `--capture logs/view.png`를 주면 5초마다 화면을 저장한다 |
| `scenario.py` | 팔, 컨베이어, 팔레트, 상자와 그 움직임 |
| `firefighter.py` | 화재 버튼 패널, 로봇에 붙는 Flow 불, 소화기를 멘 Spot과 출동·분사·복귀 |
| `server.py` | MCP 도구, ROS 2 노드, 이동 제어기, 주문 진행, 토큰 검사, 안경 말하기 시작 도우미 |
| `whip.py`, `agent.py`, `mcp_config.py` | 맥북 쪽 사본: WHIP 토큰, Agora 에이전트 시작, MCP 연결 설정 |
| `.env` | `MCP_TOKEN`, `AGORA_APP_ID`, `AGORA_APP_CERTIFICATE`. 커밋하지 않는다 |

## 문제가 생기면

| 증상 | 원인과 조치 |
|---|---|
| 화면이 끊긴다(15fps 안팎) | 전원 프로파일이 `balanced`다. `run.sh`로 켜거나 `powerprofilesctl set performance`. RAM이 15.5GB라 다른 앱도 닫는다 |
| ngrok이 바로 꺼진다(`logs/ngrok.log`에 `ERR_NGROK_334`) | 같은 계정의 주소를 다른 기기(맥북의 Agora 예제 앱 등)가 쓰고 있다. 무료 계정은 주소가 하나라 그쪽 앱을 꺼야 한다 |
| 공개 주소 호출이 421 | 서버가 공개 주소를 모르고 떴다. `run.sh`로 켜거나 `PUBLIC_HOST=<주소> .venv/bin/python server.py` |
| 401 | `Authorization: Bearer` 토큰이 `.env`와 다르다 |
| "로봇과 연결이 끊겨…" | Isaac Sim이 꺼졌거나 Play 상태가 아니다. `logs/sim.log` 확인 |
| Isaac Sim 창의 정지(■)를 눌렀다 | 장면이 처음 위치로 돌아가고 서버는 연결 끊김으로 보고 주문을 취소한다. 재생(▶)을 누르면 이어서 돈다(창은 꺼지지 않는다) |
| 팔이 움직이지 않는다 | 서버가 꺼져 있거나 `stop_all` 상태다. 팔은 서버의 허가(`/work_enable`)가 들어올 때만 움직인다 |
| 다른 셸에서 토픽 확인 | `export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` 후 `ros2 topic list` |

## 알려진 한계

- AMR은 직선으로 간다. 장애물 회피가 없으므로 스테이션을 옮길 때는 사이에 물체가 없게 한다.
- Spot도 직선으로 간다. AMR이 지나가는 길을 가로지를 수 있어서, 둘이 동시에 그 지점을 지나면 부딪힐 수 있다.
- `stop_all` 뒤에는 Spot도 멈춰 있다가 `move_robot`, `start_order`, `dispatch_fire_robot`이 들어와야 다시 움직인다. 불은 그동안 계속 탄다.
- 상자는 물리로 집지 않는다. 팔 끝과 AMR에 위치를 붙여 옮기는 연출이라 놓치지 않는 대신, 실제 파지 검증은 아니다.
- 시뮬레이션 속도는 프레임 속도를 따라간다. 프레임이 높으면 로봇도 빨리 움직인다.
- 서버가 비정상 종료하면 AMR은 마지막 속도로 계속 간다(팔은 0.5초 안에 선다). 실제 로봇에는 로봇 쪽 `cmd_vel` 타임아웃이 필요하다.
- 에셋과 터널 모두 인터넷이 필요하다.
- 이상 상황은 서버 메모리에만 있어 서버를 다시 켜면 사라진다. 화면에는 표시되지 않는다.
