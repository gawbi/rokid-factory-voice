# Factory HUD

Rokid 안경에 말하면 공장 로봇이 움직인다. 안경에 한 말은 Agora 대화형 AI, MCP 서버, ROS 2를 거쳐 NVIDIA Isaac Sim의 로봇을 움직인다.

**Agora × Rokid Physical AI Hackathon Korea 2위** (2026년 12월 6일, 서울). 최대 4인 팀전에 1인으로 출전했다. Gwangbin Kim

| 말 한마디로 주문 하나가 끝까지 | 불이 나면 사람이 승인한 뒤에만 출동 |
| --- | --- |
| ![말로 주문하자 운반 로봇이 B에서 상자를 싣는 장면. 오른쪽 아래는 안경 화면](docs/demo/order.gif) | ![로봇 팔에 불이 나고, 승인 뒤 소방 로봇이 출동하는 장면](docs/demo/fire.gif) |

![대회장에서 안경에 "멈춰", "A로 돌아와"라고 말하자 로봇 서버가 stop_all, move_robot을 받는 장면](docs/demo/voice.gif)

대회장에서 실제 안경으로 한 대화다. 오른쪽 아래 기록 줄은 로봇 서버가 그때 실제로 받은 명령이다. 로봇 동작은 편집하지 않았고, 이동 구간만 빠르게 돌렸다.
시연 영상(3분 33초): https://www.youtube.com/watch?v=1l-4XGiMBTY

요약 영상(72초): https://youtu.be/sJFBdUTT2vU

프로젝트와 상장 이름은 Factory HUD다. 12월 6일에 안경 속 앱 이름을 잠시 Voice Factory로 바꿔서, 안경에서 여는 말은 지금도 "Hi Rokid, open Voice Factory"다.

![포스터. 안경에 한 말은 Agora를 거쳐 GPU 노트북의 Isaac Sim 로봇을 움직이고, 로봇 상태는 Agora를 거치지 않고 안경 화면으로 돌아온다](docs/poster.png)

## 결과

### 실제 안경에서 된 것 (2026-12-06, 빌린 Rokid 안경과 아이폰)

서버 기록과 사용자가 직접 해 본 결과로 확인한 것이다.

- 12:48 "Hi Rokid, open Voice Factory"로 앱이 열렸다. 아이폰 Hi Rokid 앱의 `Update glasses resources`로 받았다.
- 12:49~12:52 영어 대화: 상황 묻기, 주문으로 로봇이 B에서 싣고 C에 내림, 화재 알림을 에이전트가 먼저 말함.
- 12:52~12:59 쓸어서 한국어로 바꾼 뒤 한국어 대화: 스테이션 이동, 멈춰.
- 13:52~13:54 지침을 고친 뒤 이동, 정지, 다시 가기가 모두 첫 말에 처리됐다.
- 14:25 불이 났을 때 말로 승인해서 소방 로봇이 나가 불을 껐다(우분투 쪽 확인).
- 14:45 사용자가 쓸어서 정지와 다리를 눌러 출동시키기를 해 보고 둘 다 된다고 알렸다(앱 1.0.8).

그날 실제 안경에서야 드러나 고친 것이 셋이다. 다리를 한 번 누르면 신호가 두 번 처리되던 것,
에이전트가 "보냅니다"라고 말만 하고 도구를 부르지 않던 것(지침 순서), 같은 이름으로 다시 올린 묶음을
Rokid 내려받기 주소가 예전 파일로 내주던 것이다.

### 말끝부터 응답 시작까지 걸린 시간

Agora가 대화 종료 후 돌려주는 턴 기록 기준이다. 브라우저와 Agora 사이 구간은 빠져 있다.

| 구간 | 임시 서버 (11-28, 6회) | 우분투 서버 (11-29, 끝까지 재생된 13회) |
|---|---|---|
| 말끝 판정 | 약 0.2초 | 0.2초 |
| 음성인식 | 약 0.6~0.7초 | 약 0.7초 |
| LLM 첫 글자 | 약 0.4~0.8초 | 약 0.5~0.8초 (한 번 1.4초) |
| 음성합성 첫 소리 | 약 1.0~2.0초 | 약 0.8~1.9초 |
| 합계 | 보통 약 2.5초, 길면 3.4초 | 보통 약 3.0초, 2.4~3.5초 |

가장 느린 구간은 음성합성이다. 우분투 서버의 도구 처리 시간은 3~54ms여서 전체에 거의 영향이 없다.
음성합성 값이 없는 턴(응답 전에 끊긴 턴)은 실제보다 짧게 찍히므로 합계에서 뺐다.

## 안 된 것과 한계

- 로봇은 시뮬레이션(NVIDIA Isaac Sim) 안의 로봇이다.
- 실제 안경에서 중국어로 말하기는 해 보지 않았다.
- 11-29 브라우저 시험에서 48턴 중 다수가 응답 도중 "말 시작"으로 끊겼다. 주변 소리나 스피커 소리를 사용자의 말로 듣는 것으로 추정한다. 시끄러운 곳에서는 이어폰(헤드셋)을 쓰는 편이 안전하다.
- 백엔드의 `/get_config`, `/startAgent`, `/stopAgent`에는 인증이 없다(예제 그대로다). 백엔드를 맥북 밖에 두려면 인증을 먼저 붙여야 한다.
- 안경 화면의 로봇 표시는 구간마다 정해 둔 속도로 움직인다. 실제 위치를 받아 그리는 것이 아니며, 도착 소식이 오면 스테이션에 맞춘다.
- 저장소의 안경 앱은 마이크 방식 기본값이 `half-duplex`다. 에이전트가 말하는 동안 마이크를 쉬게 해서, 그동안에는 "멈춰"가 들리지 않는다. 안경용 묶음은 `full-duplex`로 만든다.

날짜별로 확인한 것과 확인하지 못한 것은 아래 문서들에 그대로 남겨 두었다.

## 돌리는 법

```bash
git clone https://github.com/gawbi/rokid-factory-voice.git
```

- 안경 앱이 쓰는 음성 SDK는 `hud/lib/agora-aiui/`에 들어 있어 따로 설치할 것이 없다. 주최 측 공식 예제
  [rokid-agora-seoul-guide](https://github.com/shczhen/rokid-agora-seoul-guide)(`ef644f2`, MIT)의 `src/`에서 실행에 필요한 파일 아홉 개를 가져왔다.
  주최 측이 실제 안경에서 확인한 판이고, AIUI Studio가 받아 주는 구조(앱 안의 `lib/`)다.
- `agora-aiui-sdk/`는 Rokid의 원본 SDK를 참고용 서브모듈로 연결해 둔 것이다. 받지 않아도 앱은 돈다.
- 저장소에 없는 것: 비밀 값이 든 `agent/server/.env.local`(아래 준비에서 만든다)과 안경 앱 묶음 `hud.aix`.
  묶음에는 `hud/config.js`의 토큰이 그대로 들어가므로 올리지 않는다. 같은 이유로 `hud/config.js`에 실제 토큰을 넣은 채 커밋하지 않는다.

준비는 처음 한 번만 한다.

```bash
cd agent
bun install                                  # 웹 의존성 (bun 필요: npm i -g bun)
cd server
uv venv venv --python 3.12
uv pip install --python venv/bin/python -r requirements.txt -r requirements-dev.txt
cp .env.example .env.local                   # AGORA_APP_ID, AGORA_APP_CERTIFICATE 입력
```

`bun run dev`는 쓰지 않는다. pip이 없는 uv 가상환경을 지우고 다시 만들려고 한다.

실행은 터미널 두세 개로 한다.

```bash
# 1) 백엔드 + 임시 공장 MCP 서버 (:8000)
cd agent/server && venv/bin/python src/server.py

# 2) 웹 (:3000)
cd agent/web && AGENT_BACKEND_URL=http://localhost:8000 bun run dev

# 3) 임시 MCP 서버를 쓸 때만: 공개 주소 만들기
ngrok http 8000
```

브라우저에서 http://localhost:3000 을 열고 대화를 시작한다. 우분투 노트북을 쓰는 동안에는 맥북에서 ngrok을 켜지 않는다. 이유와 `MCP_ENDPOINT` 설정은 [docs/agent.md](docs/agent.md)에 있다.

테스트: `cd agent/server && venv/bin/python -m pytest tests -q` (36개. Agora 키, 안경, 로봇 없이 돈다. 푸시마다 GitHub Actions가 같은 테스트를 돌린다: [![test](https://github.com/gawbi/rokid-factory-voice/actions/workflows/test.yml/badge.svg)](https://github.com/gawbi/rokid-factory-voice/actions/workflows/test.yml))

안경 화면은 시뮬레이터로 본다.

```bash
npx @yodaos-pkg/aix-cli preview ./hud --dev --launch   # 브라우저에서 열린다, 480×352
python3 tools/hud_demo.py 3                            # 주문, 이상 상황, 화재, 정지를 3번 돌려 보여 준다
```

우분투 쪽(MCP 서버, ROS 2, Isaac Sim) 실행법은 [robot/README.md](robot/README.md)에 있다.

## 폴더와 문서

두 노트북의 코드가 이 저장소에 같이 있다.

- 앞쪽 절반(맥북): 안경 앱과 Agora 에이전트. `agent/`, `hud/`, `tools/`다.
- 뒤쪽 절반(우분투 GPU 노트북): MCP 서버, ROS 2, Isaac Sim. `robot/`이다.
  우분투 쪽에서 `git subtree`로 올리는 폴더라 맥북에서는 고치지 않는다.

`agent/`는 Agora의 [recipe-agent-mcp](https://github.com/AgoraIO-Conversational-AI/recipe-agent-mcp) 예제(MIT, `eb75235` 커밋)를 가져와 고친 것이다.
이 저장소의 첫 커밋이 예제 원본이라 `git diff $(git rev-list --max-parents=0 HEAD) HEAD -- agent`로 고친 곳을 볼 수 있다.

- [docs/agent.md](docs/agent.md): Agora 음성 에이전트의 실행과 고친 곳, 접속 제한, 화재 알림, Agora 없이 말하기
- [docs/hud.md](docs/hud.md): 안경 앱 화면 구성, 시뮬레이터, 상태를 읽는 곳, 안경 안에서의 Agora 음성 대화
- [docs/device.md](docs/device.md): 실기기 설치 두 가지 길, 필요한 장비
- [docs/hackathon.md](docs/hackathon.md): 대회 정보와 당일 확인한 것
- [TASK.md](TASK.md): 과제 원문
- [docs/Voice-Factory-Quick-Start.pdf](docs/Voice-Factory-Quick-Start.pdf): 안경을 처음 쓰는 사람을 위한 그림 설명서(영어, 한국어, 중국어)
- [docs/usage.md](docs/usage.md): 쉬운 말로 쓴 사용 방법(11월 29일 기준)
- [docs/connections.png](docs/connections.png): 연결 구조 그림

포스터, 사용 방법, 연결 구조 그림의 원본은 claude.ai의 비공개 문서라서 링크는 걸지 않았다.
