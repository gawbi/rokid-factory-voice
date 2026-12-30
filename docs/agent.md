# Agora 음성 에이전트, 화재 알림, Agora 없이 말하기

[README](../README.md)에서 옮겨 온 문서다. 본문의 경로는 저장소 루트 기준이다.

## 1단계: Agora 음성 에이전트 (브라우저)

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

우분투 노트북을 쓰는 동안에는 맥북에서 ngrok을 켜지 않는다. 두 기기가 ngrok 무료 계정의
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

- `server/src/mcp_server.py`: 임시 공장 도구 6개(메모리 안 상태, 이동은 5초)
- `server/src/server.py`: 안경 HUD용 `GET /status`, 직접 음성용 `/talk`, `/voice`, 임시 화재용 `/mock/fire`
- `server/src/voice.py`, `server/src/talk.html`: Agora 없이 말하기
- `server/src/fire_watch.py`: 화재를 에이전트가 먼저 말하게 하기
- `server/src/whip.py`, `server/src/whip.html`: 안경 방식(WHIP) 연결과 그 시험 페이지, 안경 앱용 `/whip_credentials`
- `server/src/mcp_config.py`: 서버 이름 `factory`, 허용 도구 6개, `MCP_TOKEN`이 있으면 `Authorization: Bearer` 헤더
- `server/src/agent.py`: 지침, 인사말, 음성인식 언어를 `ko`, `en`, `zh` 중에서 고른다(`/startAgent`의 `language`, 없으면 `AGENT_LANGUAGE`, 기본 `en`).
  음성인식 ARES, 음성합성 OpenAI `tts-1`(alloy), 아시아 지역. 로봇 서버의 응답은 언제나 한국어라서 영어와 중국어 지침은 뜻을 옮겨 말하게 한다
- `web/src/components/`: 화면 위쪽에 "말끝→응답" 시간 표시

테스트: `cd agent/server && venv/bin/python -m pytest tests -q` (36개. Agora 키, 안경, 로봇 없이 돈다. 푸시마다 GitHub Actions가 같은 테스트를 돌린다: [![test](https://github.com/gawbi/rokid-factory-voice/actions/workflows/test.yml/badge.svg)](https://github.com/gawbi/rokid-factory-voice/actions/workflows/test.yml))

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

### 진행 상태 (2026-11-29, 1단계 완료)

- 브라우저에서 한국어로 말해 우분투 노트북의 Isaac Sim 로봇이 움직였다. 우분투 서버 기록으로
  `get_factory_status` 1회, `move_robot` 5회(B, C, A, B, C)가 모두 200이었고, B에서 상자를 싣고 C에서 내렸다.
- 음성으로 아직 확인하지 않은 것: `start_order`, `stop_all`, `set_incident`, A, B, C 밖의 목적지를 되묻는지.
- 알려진 문제: 11-29 시험에서 48턴 중 다수가 응답 도중 "말 시작"으로 끊겼다. 주변 소리나 스피커 소리를
  사용자의 말로 듣는 것으로 추정한다. 시끄러운 곳에서는 이어폰(헤드셋)을 쓰는 편이 안전하다.

## 덧붙임: 화재 알림

우분투 쪽 Isaac Sim에서 버튼을 누르면 로봇(운반 로봇, B, C 스테이션 로봇 팔)에 불이 나고 로봇개가 끈다.
그 상태는 `/status`의 `fire` 필드로 온다(`{"robot": "amr", "name": "운반 로봇", "phase": "dispatched"}`,
단계는 차례로 `waiting`, `dispatched`, `spraying`, `returning`, `null`). 맥북은 두 군데서 받는다.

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

## 덧붙임: Agora 없이 말하기 (요금 0원, 연습용)

Agora는 에이전트가 켜져 있는 동안 분당 0.10달러(처음 300분 무료)가 든다. 로봇과 안경 화면을 연습할 때
그 시간을 쓰지 않도록, 정해진 말만 알아듣는 페이지를 따로 두었다. 해커톤 본 시연은 1단계의 Agora 경로다.

- 주소: http://localhost:8000/talk (Chrome). 버튼을 누르고 있는 동안만 듣는다. 글로 써서 보낼 수도 있다.
- 브라우저 내장 음성인식이 글자로 바꾸고, `server/src/voice.py`의 규칙이 도구 하나를 골라 MCP 서버를 직접 부른다.
  LLM이 없어서 대답이 바로 오고, 자유로운 대화는 안 된다.
- 화면의 "진짜 로봇"은 `MCP_ENDPOINT`(우분투), "가짜 로봇"은 맥북 임시 서버로 보낸다.

| 말 | 실행 |
|---|---|
| 상황, 상태, 어때, 어디 | `get_factory_status` |
| A, B, C(에이, 비, 씨) + 로 / 보내 / 이동 | `move_robot` |
| 주문 | `start_order` |
| 멈춰, 정지, 스톱, 그만 | `stop_all` (다른 말이 섞여 있어도 먼저) |
| 스테이션 + 정체 / 고장 / 정상 | `set_incident` |
| 그 밖의 목적지 | 도구를 부르지 않고 되묻는다 |
