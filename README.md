# Factory HUD

**Rokid 안경에 말하면 공장 로봇이 움직인다.** Rokid 안경(음성) → Agora 대화형 AI → MCP 서버 → ROS 2 → NVIDIA Isaac Sim.

**Agora × Rokid Physical AI Hackathon Korea 2위** (2026년 12월 6일, 서울) · 최대 4인 팀전에 1인 출전 · Gwangbin Kim

| 말 한마디로 주문 하나가 끝까지 | 불이 나면 사람이 승인한 뒤에만 출동 |
| --- | --- |
| ![말로 주문하자 운반 로봇이 B에서 상자를 싣는 장면. 오른쪽 아래는 안경 화면](docs/demo/order.gif) | ![로봇 팔에 불이 나고, 승인 뒤 소방 로봇이 출동하는 장면](docs/demo/fire.gif) |

![대회장에서 안경에 "멈춰", "A로 돌아와"라고 말하자 로봇 서버가 stop_all, move_robot을 받는 장면](docs/demo/voice.gif)

대회장에서 실제 안경으로 한 대화다. 오른쪽 아래 기록 줄은 로봇 서버가 그때 실제로 받은 명령이다. 로봇 동작은 편집하지 않았고, 이동 구간만 빠르게 돌렸다.
시연 영상(3분 33초): https://www.youtube.com/watch?v=1l-4XGiMBTY

이름: 프로젝트와 상장 이름은 **Factory HUD**다. 12월 6일에 안경 속 앱 이름을 잠시 Voice Factory로 바꿔서, 안경에서 여는 말은 지금도 "Hi Rokid, open Voice Factory"다.

두 노트북의 코드가 이 저장소에 같이 있다.

- 앞쪽 절반(맥북): 안경 앱과 Agora 에이전트. `agent/`, `hud/`, `tools/`이고 이 README가 설명한다.
- 뒤쪽 절반(우분투 GPU 노트북): MCP 서버 → ROS 2 → Isaac Sim. `robot/`이고 실행법은 [robot/README.md](robot/README.md)에 있다.
  우분투 쪽에서 `git subtree`로 올리는 폴더라 맥북에서는 고치지 않는다.

과제 원문은 [TASK.md](TASK.md).

![포스터. 안경에 한 말은 Agora를 거쳐 GPU 노트북의 Isaac Sim 로봇을 움직이고, 로봇 상태는 Agora를 거치지 않고 안경 화면으로 돌아온다](docs/poster.png)

- 안경을 처음 쓰는 사람을 위한 그림 설명서(영어·한국어·중국어): [docs/Voice-Factory-Quick-Start.pdf](docs/Voice-Factory-Quick-Start.pdf)
- 쉬운 말로 쓴 사용 방법(11월 29일 기준): [docs/usage.md](docs/usage.md)
- 연결 구조 그림: [docs/connections.png](docs/connections.png)

위 세 가지의 원본은 claude.ai의 비공개 문서다.
포스터 https://claude.ai/artifact/7tE9orPtLeAhjMZ5sBpmP1 , 사용 방법 https://claude.ai/artifact/CNa1s5MRWeiY8tQ4STkfev , 연결 구조 그림 https://claude.ai/artifact/RXRznmGXPRxi1Y9FMCN1Ni

## 받기

```bash
git clone https://github.com/gawbi/rokid-factory-voice.git
```

- 안경 앱이 쓰는 음성 SDK는 `hud/lib/agora-aiui/`에 들어 있어 따로 설치할 것이 없다. 주최 측 공식 예제
  [rokid-agora-seoul-guide](https://github.com/shczhen/rokid-agora-seoul-guide)(`ef644f2`, MIT)의 `src/`에서 실행에 필요한 파일 아홉 개를 가져왔다.
  주최 측이 실제 안경에서 확인한 판이고, AIUI Studio가 받아 주는 구조(앱 안의 `lib/`)다.
- `agora-aiui-sdk/`는 Rokid의 원본 SDK를 참고용 서브모듈로 연결해 둔 것이다. 받지 않아도 앱은 돈다.
- 저장소에 없는 것: 비밀 값이 든 `agent/server/.env.local`(아래 1단계에서 만든다)과 안경 앱 묶음 `hud.aix`.
  묶음에는 `hud/config.js`의 토큰이 그대로 들어가므로 올리지 않는다. 같은 이유로 `hud/config.js`에 실제 토큰을 넣은 채 커밋하지 않는다.

## 대회 정보 (행사 안내문, 2026-11-29 확인)

- 2026년 12월 6일(일) 서울, 장소 미정. 개인전. 진행은 주로 영어.
- 일정: 09:30 등록 → 10:15 기술 토크 → 10:45 실습 워크숍 → 12:00 점심 → **13:00~16:30 빌드** → 16:30~17:00 발표·심사 → 17:00 시상.
- 준비물: 노트북, **안드로이드폰**, 충전기, **데이터 전송이 되는 케이블과 어댑터**. Rokid 안경은 있으면 가져온다.
- 행사 전: 행사 Discord 참여(기술 문서, 샘플 프로젝트, 설정 가이드가 거기 있다), AI 코딩 도구 설정, AIUI 문서 확인, Agora 설정.
- 심사 기준(확정 전): 아이디어·혁신, 기술적 실행, AI와 하드웨어 활용(AI와 물리 세계를 얼마나 잘 잇는가), 데모 품질, 잠재적 영향.
- 안내문에 없는 것: 미리 만든 코드를 써도 되는지, 안경을 빌려주는지, 안경용 케이블 규격, 발표 시간.

### 당일 확인한 것 (2026-12-06)

- 장소는 서울 강남구 역삼로 557 제니스타 타워 4층이다. 안경은 현장에서 빌려준다(수량 한정). 상위 3명에게 상이 있다(1등 Rokid 안경과 Agora 크레딧 1,000달러).
- 주최 측 준비 가이드(Notion)와 공식 예제 `shczhen/rokid-agora-seoul-guide`(`ef644f2`)가 있다. 영어로 말하는 서울 안내원 예제이고 음성, 사진, 자막을 쓴다.
- 예제는 우리 안경 앱과 같은 SDK(`@yodaos-pkg/agora-aiui-sdk`)로 만들었다. 파일을 비교하니 `session.js`와 `http-backend.js`만 다르다.
  우리 쪽(`9f9e300`)에는 마이크 대역 설정(`audioProfile`, 기본 `low-bandwidth`)이 더 있고, 예제 쪽에는 사진, 자막, `allowPrivateHttp`(사설 IP로는 HTTP 허용)가 더 있다.
- 예제에서는 안경이 같은 와이파이의 노트북 백엔드에 `http://<노트북 IP>:8787`로 붙는다. 그래서 우리도 시작 도우미를 맥북에 두고
  안경이 와이파이로 붙게 할 수 있다. 그러려면 백엔드를 `HOST=0.0.0.0`으로 열어야 하므로 토큰 검사를 먼저 붙인다.
- 안경에 넣는 길은 AIX로 묶기, AIUI Studio Global에 올려 시험판 만들기, 안드로이드 Hi Rokid 앱으로 안경에 동기화하기 순서다. 가이드는 안드로이드폰을 적는다.
- 가이드는 Agora CLI(`agora login --region global`, `agora project doctor --feature convoai`)를 쓰고, 양방향 WHIP이 프로젝트에 켜져 있는지
  현장 Agora 담당자에게 확인하라고 한다. 우리 프로젝트는 11-29에 이미 붙었다.
- 아직 모르는 것: 미리 만든 코드를 써도 되는지, 발표 형식과 시간, 제출 방법.

### 실제 안경에서 된 것 (2026-12-06, 빌린 Rokid 안경과 아이폰)

서버 기록과 사용자가 직접 해 본 결과로 확인한 것이다.

- 12:48 "Hi Rokid, open Voice Factory"로 앱이 열렸다. 아이폰 Hi Rokid 앱의 `Update glasses resources`로 받았다.
- 12:49~12:52 영어 대화: 상황 묻기, 주문으로 로봇이 B에서 싣고 C에 내림, 화재 알림을 에이전트가 먼저 말함.
- 12:52~12:59 쓸어서 한국어로 바꾼 뒤 한국어 대화: 스테이션 이동, 멈춰.
- 13:52~13:54 지침을 고친 뒤 이동, 정지, 다시 가기가 모두 첫 말에 처리됐다.
- 14:25 불이 났을 때 말로 승인해서 소방 로봇이 나가 불을 껐다(우분투 쪽 확인).
- 14:45 사용자가 쓸어서 정지와 다리를 눌러 출동시키기를 해 보고 둘 다 된다고 알렸다(앱 1.0.8).
- 해 보지 않은 것: 중국어로 말하기.

그날 실제 안경에서야 드러나 고친 것이 셋이다. 다리를 한 번 누르면 신호가 두 번 처리되던 것,
에이전트가 "보냅니다"라고 말만 하고 도구를 부르지 않던 것(지침 순서), 같은 이름으로 다시 올린 묶음을
Rokid 내려받기 주소가 예전 파일로 내주던 것이다.

## 1단계 — Agora 음성 에이전트 (브라우저)

`agent/`는 Agora의 [recipe-agent-mcp](https://github.com/AgoraIO-Conversational-AI/recipe-agent-mcp) 예제(MIT, `eb75235` 커밋)를 가져와 고친 것이다.
이 저장소의 첫 커밋이 예제 원본이라 `git diff $(git rev-list --max-parents=0 HEAD) HEAD -- agent`로 고친 곳을 볼 수 있다.

### 준비 (처음 한 번)

```bash
cd agent
bun install                                  # 웹 의존성 (bun 필요: npm i -g bun)
cd server
uv venv venv --python 3.12
uv pip install --python venv/bin/python -r requirements.txt -r requirements-dev.txt
cp .env.example .env.local                   # AGORA_APP_ID, AGORA_APP_CERTIFICATE 입력
```

`bun run dev`는 쓰지 않는다. pip이 없는 uv 가상환경을 지우고 다시 만들려고 한다.

### 실행 (터미널 3개)

```bash
# 1) 백엔드 + 임시 공장 MCP 서버 (:8000)
cd agent/server && venv/bin/python src/server.py

# 2) 웹 (:3000)
cd agent/web && AGENT_BACKEND_URL=http://localhost:8000 bun run dev

# 3) 임시 MCP 서버를 쓸 때만: 공개 주소 만들기
ngrok http 8000
```

**우분투 노트북을 쓰는 동안에는 맥북에서 ngrok을 켜지 않는다.** 두 기기가 ngrok 무료 계정의
고정 주소 하나를 같이 쓰므로, 맥북이 주소를 잡고 있으면 우분투 쪽 터널이 열리지 않는다(`ERR_NGROK_334`).
우분투 서버를 쓸 때 맥북은 공개 주소가 필요 없다(터미널 1, 2만 켠다).

`agent/server/.env.local`의 `MCP_ENDPOINT`가 에이전트가 쓰는 공장 서버를 정한다.
바꾼 뒤에는 백엔드를 다시 띄운다.

| 연결 대상 | `MCP_ENDPOINT` | `MCP_TOKEN` | 맥북 ngrok |
|---|---|---|---|
| 우분투 노트북(Isaac Sim) | `https://debrief-rockband-tissue.ngrok-free.dev/mcp` | 우분투 `~/로키드안경/.env`의 값 | 끈다 |
| 맥북의 임시 서버 | 위와 같은 주소 | 비워도 된다 | 켠다 (우분투 쪽은 꺼져 있어야 한다) |

우분투 서버는 그 노트북에서 `./run.sh`로 켠다. 에이전트는 시작할 때 도구 목록을 가져가므로
우분투 서버가 먼저 켜져 있어야 한다.

브라우저에서 http://localhost:3000 을 열고 대화를 시작한다.

### 누가 백엔드에 접속할 수 있나

백엔드와 웹 화면은 이 맥북 안에서 온 요청만 받는다. 둘 다 `127.0.0.1`에만 연다(웹은 `web/package.json`의 `next dev -H 127.0.0.1`).
`/startAgent`는 Agora 요금을 쓰고 `/voice`는 로봇 서버 토큰으로 명령을 내리므로, 같은 와이파이의 다른 기기가 부를 수 없게 했다.
웹 화면을 와이파이에 열어 두면 그 프록시(`/api/get_config`, `/api/startAgent`)를 거쳐 백엔드가 불리므로 웹도 닫아 둔다.
`/voice`, `/talk`, `/mock/fire`, `/whip*`는 맥북에서 ngrok을 켜더라도 터널을 거쳐 온 요청을 거절한다(403).
다른 기기에 열어야 하면 `HOST=0.0.0.0`으로 띄운다.

알려진 한계가 두 가지 있다. 백엔드를 이 맥북 밖에 두려면 인증을 먼저 붙여야 한다.

- `/get_config`, `/startAgent`, `/stopAgent`에는 인증이 없다(예제 그대로다). 맥북에서 ngrok을 켠 동안에는 공개 주소로도 열려서,
  주소를 아는 사람이 이 프로젝트의 연결 토큰을 받고 에이전트를 켤 수 있다. 시험이 끝나면 터널을 끈다.
- 이 맥북의 브라우저에 열린 다른 웹 페이지가 `localhost:8000`을 부르는 것은 막지 않는다(CORS가 모두 허용이다).

### 우분투 서버로 바꾸기 전에

도구 이름이 `get_factory_status`, `move_robot`, `start_order`, `stop_all`, `set_incident`와 정확히 같은지 확인한다.
(`start_order`는 우분투 쪽에서 추가한 다섯 번째 도구다. B에서 상자를 싣고 C로 나른다.)
하나라도 다르면 에이전트가 오류 없이 응답 중에 멈춘다(`server/src/mcp_config.py`의 `FACTORY_TOOLS`).

### 고친 곳

- `server/src/mcp_server.py` — 임시 공장 도구 6개(메모리 안 상태, 이동은 5초)
- `server/src/server.py` — 안경 HUD용 `GET /status`, 직접 음성용 `/talk`·`/voice`, 임시 화재용 `/mock/fire`
- `server/src/voice.py`, `server/src/talk.html` — Agora 없이 말하기
- `server/src/fire_watch.py` — 화재를 에이전트가 먼저 말하게 하기
- `server/src/whip.py`, `server/src/whip.html` — 안경 방식(WHIP) 연결과 그 시험 페이지, 안경 앱용 `/whip_credentials`
- `server/src/mcp_config.py` — 서버 이름 `factory`, 허용 도구 6개, `MCP_TOKEN`이 있으면 `Authorization: Bearer` 헤더
- `server/src/agent.py` — 지침, 인사말, 음성인식 언어를 `ko`, `en`, `zh` 중에서 고른다(`/startAgent`의 `language`, 없으면 `AGENT_LANGUAGE`, 기본 `en`).
  음성인식 ARES, 음성합성 OpenAI `tts-1`(alloy), 아시아 지역. 로봇 서버의 응답은 언제나 한국어라서 영어와 중국어 지침은 뜻을 옮겨 말하게 한다
- `web/src/components/` — 화면 위쪽에 "말끝→응답" 시간 표시

테스트: `cd agent/server && venv/bin/python -m pytest tests -q` (36개. Agora 키, 안경, 로봇 없이 돈다. 푸시마다 GitHub Actions가 같은 테스트를 돌린다: [![test](https://github.com/gawbi/rokid-factory-voice/actions/workflows/test.yml/badge.svg)](https://github.com/gawbi/rokid-factory-voice/actions/workflows/test.yml))

### 말끝 → 응답 시작 시간

Agora가 대화 종료 후 돌려주는 턴 기록 기준이다. 브라우저↔Agora 구간은 빠져 있다.

| 구간 | 임시 서버 (11-28, 6회) | 우분투 서버 (11-29, 끝까지 재생된 13회) |
|---|---|---|
| 말끝 판정 | 약 0.2초 | 0.2초 |
| 음성인식 | 약 0.6~0.7초 | 약 0.7초 |
| LLM 첫 글자 | 약 0.4~0.8초 | 약 0.5~0.8초 (한 번 1.4초) |
| 음성합성 첫 소리 | 약 1.0~2.0초 | 약 0.8~1.9초 |
| 합계 | 보통 약 2.5초, 길면 3.4초 | 보통 약 3.0초, 2.4~3.5초 |

가장 느린 구간은 음성합성이다. 우분투 서버의 도구 처리 시간은 3~54ms여서 전체에 거의 영향이 없다.
음성합성 값이 없는 턴(응답 전에 끊긴 턴)은 실제보다 짧게 찍히므로 합계에서 뺐다.

### 진행 상태 (2026-11-29, 1단계 완료)

- 브라우저에서 한국어로 말해 우분투 노트북의 Isaac Sim 로봇이 움직였다. 우분투 서버 기록으로
  `get_factory_status` 1회, `move_robot` 5회(B, C, A, B, C)가 모두 200이었고, B에서 상자를 싣고 C에서 내렸다.
- 음성으로 아직 확인하지 않은 것: `start_order`, `stop_all`, `set_incident`, A·B·C 밖의 목적지를 되묻는지.
- 알려진 문제: 11-29 시험에서 48턴 중 다수가 응답 도중 "말 시작"으로 끊겼다. 주변 소리나 스피커 소리를
  사용자의 말로 듣는 것으로 추정한다. 시끄러운 곳에서는 이어폰(헤드셋)을 쓰는 편이 안전하다.

## 덧붙임 — 화재 알림

우분투 쪽 Isaac Sim에서 버튼을 누르면 로봇(운반 로봇, B·C 스테이션 로봇 팔)에 불이 나고 로봇개가 끈다.
그 상태는 `/status`의 `fire` 필드로 온다(`{"robot": "amr", "name": "운반 로봇", "phase": "dispatched"}`,
단계는 `waiting` → `dispatched` → `spraying` → `returning` → `null`). 맥북은 두 군데서 받는다.

2026-12-06부터 소방 로봇은 저절로 나가지 않는다. 불이 나면 `waiting`(출동 승인 대기)에서 멈추고,
안경을 쓴 사람이 승인해야 나간다. 승인은 말로 하거나("Yes, send it", "출동시켜") 안경 다리를 누르면 되고,
둘 다 MCP 도구 `dispatch_fire_robot()`(인자 없음)을 부른다. 14:25에 실제 안경에서 음성 승인으로 소방 로봇이 나가
불을 끄는 것을 우분투 쪽이 확인했고, 14:45에는 사용자가 안경 다리를 눌러 출동시키는 것도 해 보고 된다고 알렸다.


- 안경 HUD: 화면 맨 위에 `화재` 상자와 `운반 로봇 · 출동 승인 대기/출동/진화 중/진화 완료`를 띄운다.
  승인 대기 중에는 왼쪽 위 칸이 `PRESS = DISPATCH`가 되고, 안경 다리를 누르거나 쓸면 출동한다.
- 음성: 대화가 켜져 있는 동안 백엔드(`server/src/fire_watch.py`)가 `/status`를 지켜보다가, 불이 난 순간과
  꺼진 순간에 서버가 준 문장을 Agora 에이전트가 먼저 말하게 한다(Agora의 speak API, 끼어들기 불가로 보냄).
  대화가 없을 때는 주소를 읽지 않는다.

맥북 임시 서버로 시험할 때는 불을 직접 낸다. 음성 알림까지 보려면 백엔드를
`FACTORY_STATUS_URL=http://localhost:8000/status`로 띄운다(평소에는 우분투 주소를 본다).

```bash
curl -X POST localhost:8000/mock/fire -H 'Content-Type: application/json' -d '{"robot":"amr","phase":"waiting"}'
curl -X POST localhost:8000/mock/fire -H 'Content-Type: application/json' -d '{"robot":null}'   # 끄기
```

확인한 것(2026-11-29, 임시 서버): HUD에 화재 상자가 뜨고, speak 요청 두 번이 Agora에서 오류 없이 받아들여졌다.
확인하지 못한 것: 그 소리가 실제로 들리는지(빈 채널로 시험했다), 우분투의 실제 `fire` 값.

## 덧붙임 — Agora 없이 말하기 (요금 0원, 연습용)

Agora는 에이전트가 켜져 있는 동안 분당 0.10달러(처음 300분 무료)가 든다. 로봇과 안경 화면을 연습할 때
그 시간을 쓰지 않도록, 정해진 말만 알아듣는 페이지를 따로 두었다. 해커톤 본 시연은 1단계의 Agora 경로다.

- 주소: http://localhost:8000/talk (Chrome). 버튼을 누르고 있는 동안만 듣는다. 글로 써서 보낼 수도 있다.
- 브라우저 내장 음성인식이 글자로 바꾸고, `server/src/voice.py`의 규칙이 도구 하나를 골라 MCP 서버를 직접 부른다.
  LLM이 없어서 대답이 바로 오고, 자유로운 대화는 안 된다.
- 화면의 "진짜 로봇"은 `MCP_ENDPOINT`(우분투), "가짜 로봇"은 맥북 임시 서버로 보낸다.

| 말 | 실행 |
|---|---|
| 상황, 상태, 어때, 어디 | `get_factory_status` |
| A·B·C(에이·비·씨) + 로 / 보내 / 이동 | `move_robot` |
| 주문 | `start_order` |
| 멈춰, 정지, 스톱, 그만 | `stop_all` (다른 말이 섞여 있어도 먼저) |
| 스테이션 + 정체 / 고장 / 정상 | `set_incident` |
| 그 밖의 목적지 | 도구를 부르지 않고 되묻는다 |

## 2단계 — Rokid AIUI HUD (시뮬레이터)

`hud/`는 Rokid 공식 생성기(`npm create @yodaos-pkg/aiui-agent@latest hud`)로 만든 안경 앱이다.
화면은 `hud/pages/index/index.ink` 한 장이고, 공장 상태가 바뀔 때마다 받아서 그린다.
2026-12-06에 Rokid의 초록 단색 화면 디자인 규칙(`yodaos-project/AIUI`의 `skills/aiui-dev/references/design/monochrome-green.md`)에
맞춰 다시 그렸다. 그 전 화면은 `hud-v1` 태그에 있고, 그때의 시뮬레이터 화면은 `hud-simulator.png`다.

- 맨 윗줄: 서버 연결 상태, 지금 언어, 이상 상황(`! B JAM`), 말하기 단추
- 가운데: 로봇 위치(`A`) 또는 이동 구간(`B → C`), 오른쪽에 상태(`IDLE`, `MOVING`, `STOPPED`)와 상자 상태
- 선로: A, B, C를 잇는 선 위에서 로봇 표시가 움직이고, 가는 구간은 밝아진다. 표시의 속도는 구간마다 정해 둔 값이다.
  실제 위치를 받아 그리는 것이 아니며, 도착 소식이 오면 스테이션에 맞춘다
- 주문 줄: `LOAD AT B`, `UNLOAD AT C` 두 단계 중 지금 단계와 결과(`DONE`, `STOPPED`, `CANCELLED`)
- 화재 칸: 불이 나면 점선 테두리 칸이 깜박인다
- 맨 아랫줄: 자막. 서버가 `/status`의 `talk`(`{"user": …, "agent": …}`)으로 주는 마지막 말 두 줄이다. 없으면 안내 문구를 띄운다

글자는 영어(기본), 중국어, 한국어 세 가지다. 처음 언어는 `hud/config.js`의 `language`이고, 안경 다리를 쓸어 넘기면
(`ArrowUp`, `ArrowDown`) 다음 언어로 바뀐다. 말하기도 그 언어로 시작하고(`/startAgent`의 `language`), 대화 중에 바꾸면 새 언어로 다시 시작한다.

![안경 화면, 영어](docs/hud-en.png)

중국어 화면은 [docs/hud-zh.png](docs/hud-zh.png), 화재 화면은 [docs/hud-fire.png](docs/hud-fire.png)에 있다. 셋 다 가짜 상태 서버에 붙여 찍은 것이다.

### 실행

```bash
# 1) 상태를 주는 서버: 맥북 임시 서버(1단계의 백엔드)가 /status 를 준다
cd agent/server && venv/bin/python src/server.py

# 2) 시뮬레이터 (브라우저에서 열린다, 480×352)
npx @yodaos-pkg/aix-cli preview ./hud --dev --launch

# 검사
npx @yodaos-pkg/aix-cli check ./hud
```

생성기가 안내하는 `npm start`는 없다(`package.json`에 스크립트가 없다). 위 `aix preview`를 쓴다.

임시 서버는 공개 주소가 없어 음성으로는 움직일 수 없다. 대신 아래처럼 도구를 직접 부르면
시뮬레이터 화면이 2초 안에 따라온다.

```bash
python3 tools/hud_demo.py 3          # 주문 → 이상 상황 → 화재 → 정지를 3번 돌려 보여 준다
python3 tools/mock_call.py start_order
python3 tools/mock_call.py move_robot '{"station":"B"}'
python3 tools/mock_call.py set_incident '{"station":"B","kind":"정체"}'
python3 tools/mock_call.py stop_all
```

### 상태를 읽는 곳

`hud/config.js`의 `statusURL`, `statusToken` 두 값이 정한다. 응답 모양은 우분투 서버가 정한 것이고
(2026-11-29), 맥북 임시 서버도 같은 필드로 맞췄다. 모양이 달라지면 `index.ink`의 `toView()`만 고친다.

```json
{"connected": true, "robot_at": null, "moving": true, "target": "C", "cargo": "loaded",
 "order": "deliver", "halted": false, "incidents": {"B": "정체"}, "summary": "…", "version": "ee94965d"}
```

- `robot_at`은 스테이션 사이에 있으면 `null`이다. HUD는 마지막으로 본 스테이션을 출발지로 보여 준다.
- `cargo`는 `empty`, `loading`, `loaded`, `unloading`. `halted`는 `stop_all` 뒤 다음 명령 전까지 `true`.
- HUD는 `GET /status?since=<직전 version>`으로 읽는다. 우분투 서버는 상태가 바뀌거나 25초가 지날 때까지
  기다렸다가 답하므로, 변화는 바로 오고 가만히 있을 때는 시간당 약 144건만 쓴다. ngrok 무료 한도가
  월 20,000건이라 1~2초마다 읽으면 몇 시간 만에 바닥나고, 그러면 같은 주소를 쓰는 음성 도구도 막힐 수 있다.
- 안경의 AIUI가 25초짜리 응답을 기다려 주는지는 실기기에서 확인하지 못했다. 안경에서는 요청이 기본 5초에
  끊긴다는 공개 보고가 있어(yodaos-project/AIUI#74) `fetch`에 `timeout: 35000`을 넣어 두었다(공식 문서의
  `options.timeout`). 그래도 안 되면 5초 이상 간격의 주기적 읽기로 바꾼다.

| 쓰는 곳 | `statusURL` | `statusToken` |
|---|---|---|
| 시뮬레이터 + 맥북 임시 서버 | `http://localhost:8000/status` | 비움 |
| 실제 안경 + 우분투 서버 | `https://debrief-rockband-tissue.ngrok-free.dev/status` | `MCP_TOKEN` 값 |

우분투 서버의 `GET /status`는 만들어졌지만(2026-11-29) HUD와 실제로 이어 본 적은 없다. 실제 안경은 HTTPS만 되고 같은 와이파이의
기기에 직접 붙지 못하므로(공식 문서), 실기기에서는 반드시 우분투 공개 주소를 쓴다.

### 안경 안에서 Agora 음성 대화 — Agora 쪽은 된다, 안경 쪽이 남았다 (2026-11-29)

Rokid가 낸 `yodaos-project/agora-aiui-sdk`(이 폴더의 `agora-aiui-sdk/`에 받아 둠)는 안경을 Agora의
"duplex WHIP" 창구에 일반 WebRTC로 붙인다. 문서는 Agora에 이 기능을 켜 달라고 요청하라고 적지만,
**이 프로젝트의 App ID로는 이미 받아들여진다.**

확인한 것(맥북이 안경 역할, 진짜 로봇 서버는 꺼진 상태):

- 창구 `https://ap-webrtc-whip.ap.sd-rtn.com`에 SDK와 같은 주소·토큰 형식으로 붙으니 201과 양방향(`sendrecv`) 응답이 왔다.
- 1단계의 에이전트(같은 지침, 같은 MCP 설정)를 그 채널에 띄워 인사말 → 녹음한 질문 → 대답이 오갔다.
  Agora 턴 기록: 질문 1.58초를 듣고 2.2초짜리 대답을 재생, 말끝→응답 4.1초.
- **문자열 계정으로 붙어야 한다.** 숫자 `Uid`로 붙으면 입장은 되는데 소리가 양쪽 다 흐르지 않았다.
  그래서 에이전트도 문자열 계정으로 시작한다(`/startAgent`의 `stringUid: true`).
- Agora AI Studio의 게시된 파이프라인은 필요 없었다. 에이전트는 지금처럼 우리 백엔드가 직접 시작한다.

직접 해 보기: 맥북에서 http://localhost:8000/whip 을 열고 "시작"을 누른다(맥북 마이크·스피커가 안경 역할).
관련 코드는 `server/src/whip.py`(토큰·주소), `server/src/whip.html`, `server.py`의 `/whip_session`·`/whip_close`.

#### 안경 앱의 말하기 (2026-11-29 추가)

`hud/`에 SDK를 넣었다(`hud/lib/agora-aiui/`).
화면 오른쪽 위의 `TALK` 단추가 그 표시다. 안경 다리를 한 번 누르면 켜지고, 다시 누르면 꺼진다.
누르기는 기기에 따라 `Enter`로도 `GlobalHook`으로도 오고 한 번에 둘 다 올 수도 있어서, 주최 측 공식 예제처럼 처리했다.
켤 때는 둘 다 받고 끌 때는 `Enter`만 받으며, 하나를 처리한 뒤 1초 동안은 다음 신호를 버린다. 대화 중에 뒤로 가면(`Backspace`) 에이전트를 먼저 끄고 화면을 닫는다.

1. 앱이 시작 도우미의 `POST /whip_credentials`로 연결 정보(채널, 계정, 10분짜리 토큰)를 받는다.
2. SDK의 직접 연결 모드(`createAgoraVoiceSession({ connection })`)로 안경의 마이크·스피커를 Agora에 잇는다.
3. 앱이 `POST /startAgent`(`stringUid: true`)로 에이전트를 켠다. 끌 때는 `POST /stopAgent`.

접속할 곳과 마이크 방식은 `hud/config.js`에 모았다(로봇 상태 주소, 시작 도우미 주소, 토큰, `microphoneMode`).
저장소의 기본은 `half-duplex`다. 에이전트가 말하는 동안 마이크를 쉬게 해서, 그동안에는 "멈춰"가 들리지 않는다.
안경용 묶음(`tools/pack_glasses.py`)은 `full-duplex`로 만든다. 주최 측 공식 예제가 안경에서 쓰는 값이고, 말하는 도중에도 "Stop"이 들어간다
(2026-12-06 맥북 브라우저에서 확인). 안경에서 에이전트가 제 목소리를 듣고 끊기면 `half-duplex`로 다시 묶는다.

**말하기는 전체 화면(`_blank`)에서만 된다.** 안경의 런타임은 카드(`_current`)에서 소리 재생을 막는다
("AudioContext.resume is unavailable while InkView target is _current"). 그래서 페이지에 `"target": "_blank"`를
선언했고, 카드로 열린 상태에서 누르면 `전체 화면에서 말하기`라고 안내한다(안경에서는 카드를 두 번 누르면 전체 화면이 된다).

`aix preview`는 페이지를 항상 카드로 열어서 말하기를 시험할 수 없다. 대신 전체 화면으로 여는 실행기를 쓴다.

```bash
npm install --prefix tools/ink-web --ignore-scripts @yodaos-pkg/ink@0.20.1   # 처음 한 번 (약 18MB)
cd agent/server && venv/bin/python src/server.py                            # 시작 도우미 (맥북 백엔드)
python3 tools/hud_fullscreen.py                                             # http://127.0.0.1:8765/ 를 Chrome 에서 연다
```

확인한 것(실행기 + 녹음한 질문을 마이크로): Enter → `연결 중` → `● 듣는 중`, SDK 상태 running/connected/running,
Agora 턴 기록에 인사말과 질문(1.58초) → 대답(3.8초, 말끝→응답 3.4초). 로봇 서버가 꺼져 있어 도구 호출은 빠졌다.

남은 것:

1. 안경이 접속하는 "시작 도우미"는 우분투 서버에 둔다(2026-12-06 사용자 결정). `robot/server.py`에 같은 세 경로가 있다.
   안경용 묶음은 `python3 tools/pack_glasses.py`로 만든다. 우분투 공개 주소와 토큰을 `agent/server/.env.local`에서 읽어
   묶음(`hud-glasses.aix`)에만 넣으므로 저장소의 `hud/config.js`는 `localhost` 그대로다.
   맥북 백엔드의 시작 도우미는 이 맥북의 시뮬레이터와 전체 화면 실행기가 쓴다.
2. 실제 안경에서의 동작. 위 확인은 브라우저용 런타임(Ink Web)에서 한 것이고, 안경은 다른 런타임이다.
   SDK 문서도 실기기 확인이 필요하다고 적고 있다.
3. Studio에 올린 버전은 말하기를 넣기 전 것이다. 다시 묶어 올려야 한다(`hud-glasses.aix`, SDK 포함 약 39KB).

안경에서 말하기가 끝내 안 되면 쓰는 예비 구조는 "안경은 HUD만, 음성은 노트북 브라우저"다(1단계 그대로).

## 3단계 — 실기기 설치

공식 문서(`yodaos-project/AIUI`의 `debug/cli_device_debug`, `debug/real_device_debug`)에 길이 두 가지 있다.

### 길 1: 맥북에서 케이블로 직접 설치 (ADB)

```bash
brew install --cask android-platform-tools   # adb. 이 맥북에는 설치해 두었다(2026-11-29)
adb devices                              # 안경이 device 로 보여야 한다. unauthorized 면 안경에서 디버깅 허용
npx @yodaos-pkg/aix-cli device           # 개발자 모드, 설치된 에이전트 확인
npx @yodaos-pkg/aix-cli install ./hud    # 묶어서 설치 (aix pack 을 따로 할 필요 없다)
npx @yodaos-pkg/aix-cli launch-page ./hud
```

설치 전에 `hud/config.js`의 `statusURL`, `statusToken`을 우분투 서버 값으로 바꾼다.
`hud/`가 설치 파일로 묶이는 것까지는 확인했다(`aix pack`, 2026-11-29). 안경이 없어 그 뒤는 해 보지 못했다.

### 길 2: AIUI Studio에 올리고 휴대폰 앱으로 내려받기

Studio 쪽 절반은 해 두었다(2026-11-29): `hud/`를 묶은 `hud.aix`를 "New Agent → .aix Import"로 올렸고,
이름 "Factory HUD", 분류 Work로 "Package and Save"까지 눌러 "Debug version ready"가 떴다. 초안(Draft)이고
심사 제출은 하지 않았다. 올린 것은 토큰이 없는 `localhost` 버전이라 안경에서는 `연결 끊김`이 뜬다.
실제로 쓰려면 주소와 토큰을 넣어 다시 묶어 올려야 하는데, 그러면 토큰이 Rokid 서버에 올라간다.

2026-12-06에 사용자 승인을 받고 실제 주소와 토큰이 든 `hud-glasses.aix`(약 26KB)를 올렸다. Studio 1.4.0에서는 왼쪽에서 Factory HUD를 고른 뒤
Device Debug 탭 아래쪽의 `Upload AIX package`로 올린다. 올리고 나서 `Debug version ready`가 됐고, 묶음 정보의 MD5가 맥북 파일과 같았다.

- 묶음에 `.d.ts`나 `node_modules`가 들어 있으면 Studio 검사에서 거절된다(`Invalid JS/TS: Expected from but found string`).
  그래서 SDK를 `hud/lib/agora-aiui/`의 `.js` 파일만으로 두었다.
- `Repackage and Save`는 누르지 않았다. Studio에 남아 있는 11-29의 옛 소스로 다시 묶일 수 있다.
- 다시 올릴 때는 파일 이름을 매번 새로 붙인다(예: `vf-1206-1332-<아무 글자>.aix`). 같은 이름으로 올리면 Rokid의 내려받기 주소가
  예전 파일을 30일 동안 그대로 내준다(응답의 `x-swift-cachetime: 2592000`). 12-06에 고친 묶음을 같은 이름으로 올렸다가
  Studio 정보 창에 예전 MD5가 보여서 알았다. 내려받기 주소는 로그인 없이 열리므로, 이름을 추측하기 어렵게 붙인다.
- Studio의 앱 이름은 12-06에 `Voice Factory`로 바꿨다. 안경에서는 "Hi Rokid, open Voice Factory"로 연다.
  Hi Rokid 앱의 개발자 화면에 앱 목록이 뜨는 것이 아니라, 받은 뒤 말로 부르는 방식이다.
- 토큰은 우분투 서버의 `MCP_TOKEN`이다. 대회가 끝나면 새 값으로 바꾼다.

Studio(웹)에서 묶어 저장한 뒤, Hi Rokid 앱의 설정 → 개발자 옵션 → AIUI → "안경 리소스 업데이트"로 받는다.
안경이 Hi Rokid 앱과 연결돼 있어야 한다.

### 안경을 받은 날: 누가 무엇을 하나

사용자가 할 일(안경과 휴대폰을 손으로 만져야 하는 것만):

1. 안경을 충전하고 켠다.
2. 휴대폰에 Hi Rokid 앱을 설치하고 Rokid 계정으로 로그인한 뒤 안경과 블루투스로 연결한다.
3. 앱의 설정 → 개발자 옵션 → AIUI 메뉴가 보이는지 본다. 아이폰에서 안 보이면 안드로이드폰이 필요하다는 뜻이다.
4. 안경을 케이블로 맥북에 꽂는다. 안경이나 앱에 "디버깅 허용"을 묻는 창이 뜨면 허용한다.
5. Claude에게 "꽂았어"라고 알린다.

Claude가 할 일(맥북 명령):

1. `adb devices`로 안경이 `device`로 보이는지 확인한다. 안 보이면 케이블 문제로 보고 길 2로 간다.
2. `aix device`로 개발자 모드와 설치 상태를 본다.
3. `hud/config.js`의 `statusURL`, `statusToken`을 우분투 서버 값으로 바꾸고 `aix install ./hud`, `aix launch-page ./hud`.
4. 사용자에게 안경에 무엇이 보이는지 묻고, 한글이 깨지지 않는지와 상태가 바뀔 때 화면이 따라오는지 확인한다.
5. 막히면 길 2(Studio에 올리고 휴대폰 앱으로 내려받기)로 바꾼다.

안경에서 디버깅을 켜는 구체적인 방법은 공식 문서에 없다("Connect the glasses and allow debugging"가 전부다).

### 필요한 장비와 아직 모르는 것

| 질문 | 답 |
|---|---|
| 맥북에서 USB로 직접 설치할 수 있나 | 문서상 된다(길 1). 필요한 `adb`는 맥북에 설치해 두었다 |
| 어떤 케이블인가 | 공식 문서에 없다. 여러 사용자 글이 같은 말을 한다: 기본 자석 충전 케이블(3핀)은 충전만 되고, ADB에는 5핀 개발용 케이블이 필요하다. Rokid 해외 스토어의 "Rokid Glasses Prototype → Cable only"가 39.99달러, 배송 약 2주라는 글이 있다. 공식 케이블은 컴퓨터 쪽이 USB-A라서 맥북에는 USB-A→C 어댑터가 필요하다 |
| 안드로이드폰이 반드시 필요한가 | **필요하다고 본다.** 행사 안내문이 준비물로 안드로이드폰을 적었다. Rokid 문서에는 명시가 없지만 `aix install`이 "휴대폰 업로드 결과"까지 확인한다고 적혀 있다 |
| 아이폰으로 되나 | **필요한 메뉴는 아이폰 앱에도 있다. 끝까지 된 사례는 찾지 못했다.** App Store의 Hi Rokid 1.9.0 변경 내역에 "개발자 옵션 추가, AIUI Agent 디버깅 지원"이 있고(안경 시스템 1.21.009 이상 필요), 아이폰 사용자의 공개 문의(yodaos-project/AIUI#89)에 개발자 화면의 "Glasses ADB debugging"과 "AIUI Update glasses resource"가 적혀 있다. 다만 그 사용자는 중국 내수판 안경이라 내려받기에 실패했고 답을 받지 못했다. 행사 안내문은 안드로이드폰만 적었다 |
| 안경의 인터넷 | 와이파이가 꺼져 있으면 연결된 휴대폰 앱을 거쳐 나간다(공식 문서). 그래서 휴대폰 앱 연결은 어차피 필요할 가능성이 높다 |

결론(2026-11-29 사용자 결정): **아이폰으로 간다.** 필요한 메뉴가 아이폰 앱에 있는 것까지는 확인됐다.
안내문이 안드로이드폰을 적은 이유는 모르므로, 하루 빌릴 수 있는 안드로이드폰이 있으면 보험으로 챙긴다.
맥북에는 USB-A 기기를 꽂을 어댑터(USB-A→C)를 챙긴다.

길 2(Studio + 휴대폰 앱)를 쓸 때 알려진 함정: 안경이 휴대폰 핫스팟에 물려 있으면 내려받기가 안 되고,
휴대폰과 안경을 같은 일반 와이파이에 두니 됐다는 한국 사용자 보고가 있다(yodaos-project/AIUI#70).
Studio에는 "New Agent → Import from local folder"로 `hud/` 폴더를 그대로 올릴 수 있다고 한다(같은 글).

행사 Discord에서 물을 것:

1. 안경을 현장에서 빌려주는가, 안경과 맥북을 잇는 케이블은 어떤 규격인가.
2. Agora 프로젝트에 duplex WHIP을 켜 줄 수 있는가(안경 안에서 음성을 돌리려면 필요).
3. Conversational AI Engine 크레딧을 주는가.
4. 미리 만든 코드와 환경을 어디까지 쓸 수 있는가.
5. 현장 네트워크에서 외부 터널(ngrok)을 쓸 수 있는가.
6. 아이폰만 있어도 실습 워크숍을 따라갈 수 있는가.
