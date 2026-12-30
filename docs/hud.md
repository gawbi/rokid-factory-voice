# Rokid AIUI 안경 앱 (HUD)

[README](../README.md)에서 옮겨 온 문서다. 본문의 경로는 저장소 루트 기준이다.

에이전트 쪽은 [agent.md](agent.md), 실기기 설치는 [device.md](device.md)에 있다.

## 2단계: Rokid AIUI HUD (시뮬레이터)

`hud/`는 Rokid 공식 생성기(`npm create @yodaos-pkg/aiui-agent@latest hud`)로 만든 안경 앱이다.
화면은 `hud/pages/index/index.ink` 한 장이고, 공장 상태가 바뀔 때마다 받아서 그린다.
2026-12-06에 Rokid의 초록 단색 화면 디자인 규칙(`yodaos-project/AIUI`의 `skills/aiui-dev/references/design/monochrome-green.md`)에
맞춰 다시 그렸다. 그 전 화면은 `hud-v1` 태그에 있고, 그때의 시뮬레이터 화면은 저장소 루트의 `hud-simulator.png`다.

- 맨 윗줄: 서버 연결 상태, 지금 언어, 이상 상황(`! B JAM`), 말하기 단추
- 가운데: 로봇 위치(`A`) 또는 이동 구간(`B → C`), 오른쪽에 상태(`IDLE`, `MOVING`, `STOPPED`)와 상자 상태
- 선로: A, B, C를 잇는 선 위에서 로봇 표시가 움직이고, 가는 구간은 밝아진다. 표시의 속도는 구간마다 정해 둔 값이다.
  실제 위치를 받아 그리는 것이 아니며, 도착 소식이 오면 스테이션에 맞춘다
- 주문 줄: `LOAD AT B`, `UNLOAD AT C` 두 단계 중 지금 단계와 결과(`DONE`, `STOPPED`, `CANCELLED`)
- 화재 칸: 불이 나면 점선 테두리 칸이 깜박인다
- 맨 아랫줄: 자막. 서버가 `/status`의 `talk`(`{"user": …, "agent": …}`)으로 주는 마지막 말 두 줄이다. 없으면 안내 문구를 띄운다

글자는 영어(기본), 중국어, 한국어 세 가지다. 처음 언어는 `hud/config.js`의 `language`이고, 안경 다리를 쓸어 넘기면
(`ArrowUp`, `ArrowDown`) 다음 언어로 바뀐다. 말하기도 그 언어로 시작하고(`/startAgent`의 `language`), 대화 중에 바꾸면 새 언어로 다시 시작한다.

![안경 화면, 영어](hud-en.png)

중국어 화면은 [docs/hud-zh.png](hud-zh.png), 화재 화면은 [docs/hud-fire.png](hud-fire.png)에 있다. 셋 다 가짜 상태 서버에 붙여 찍은 것이다.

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

### 안경 안에서 Agora 음성 대화: Agora 쪽은 된다, 안경 쪽이 남았다 (2026-11-29)

Rokid가 낸 `yodaos-project/agora-aiui-sdk`(이 폴더의 `agora-aiui-sdk/`에 받아 둠)는 안경을 Agora의
"duplex WHIP" 창구에 일반 WebRTC로 붙인다. 문서는 Agora에 이 기능을 켜 달라고 요청하라고 적지만,
이 프로젝트의 App ID로는 이미 받아들여진다.

확인한 것(맥북이 안경 역할, 진짜 로봇 서버는 꺼진 상태):

- 창구 `https://ap-webrtc-whip.ap.sd-rtn.com`에 SDK와 같은 주소, 토큰 형식으로 붙으니 201과 양방향(`sendrecv`) 응답이 왔다.
- 1단계의 에이전트(같은 지침, 같은 MCP 설정)를 그 채널에 띄워 인사말, 녹음한 질문, 대답이 오갔다.
  Agora 턴 기록: 질문 1.58초를 듣고 2.2초짜리 대답을 재생, 말끝부터 응답까지 4.1초.
- 문자열 계정으로 붙어야 한다. 숫자 `Uid`로 붙으면 입장은 되는데 소리가 양쪽 다 흐르지 않았다.
  그래서 에이전트도 문자열 계정으로 시작한다(`/startAgent`의 `stringUid: true`).
- Agora AI Studio의 게시된 파이프라인은 필요 없었다. 에이전트는 지금처럼 우리 백엔드가 직접 시작한다.

직접 해 보기: 맥북에서 http://localhost:8000/whip 을 열고 "시작"을 누른다(맥북 마이크, 스피커가 안경 역할).
관련 코드는 `server/src/whip.py`(토큰, 주소), `server/src/whip.html`, `server.py`의 `/whip_session`, `/whip_close`.

#### 안경 앱의 말하기 (2026-11-29 추가)

`hud/`에 SDK를 넣었다(`hud/lib/agora-aiui/`).
화면 오른쪽 위의 `TALK` 단추가 그 표시다. 안경 다리를 한 번 누르면 켜지고, 다시 누르면 꺼진다.
누르기는 기기에 따라 `Enter`로도 `GlobalHook`으로도 오고 한 번에 둘 다 올 수도 있어서, 주최 측 공식 예제처럼 처리했다.
켤 때는 둘 다 받고 끌 때는 `Enter`만 받으며, 하나를 처리한 뒤 1초 동안은 다음 신호를 버린다. 대화 중에 뒤로 가면(`Backspace`) 에이전트를 먼저 끄고 화면을 닫는다.

1. 앱이 시작 도우미의 `POST /whip_credentials`로 연결 정보(채널, 계정, 10분짜리 토큰)를 받는다.
2. SDK의 직접 연결 모드(`createAgoraVoiceSession({ connection })`)로 안경의 마이크, 스피커를 Agora에 잇는다.
3. 앱이 `POST /startAgent`(`stringUid: true`)로 에이전트를 켠다. 끌 때는 `POST /stopAgent`.

접속할 곳과 마이크 방식은 `hud/config.js`에 모았다(로봇 상태 주소, 시작 도우미 주소, 토큰, `microphoneMode`).
저장소의 기본은 `half-duplex`다. 에이전트가 말하는 동안 마이크를 쉬게 해서, 그동안에는 "멈춰"가 들리지 않는다.
안경용 묶음(`tools/pack_glasses.py`)은 `full-duplex`로 만든다. 주최 측 공식 예제가 안경에서 쓰는 값이고, 말하는 도중에도 "Stop"이 들어간다
(2026-12-06 맥북 브라우저에서 확인). 안경에서 에이전트가 제 목소리를 듣고 끊기면 `half-duplex`로 다시 묶는다.

말하기는 전체 화면(`_blank`)에서만 된다. 안경의 런타임은 카드(`_current`)에서 소리 재생을 막는다
("AudioContext.resume is unavailable while InkView target is _current"). 그래서 페이지에 `"target": "_blank"`를
선언했고, 카드로 열린 상태에서 누르면 `전체 화면에서 말하기`라고 안내한다(안경에서는 카드를 두 번 누르면 전체 화면이 된다).

`aix preview`는 페이지를 항상 카드로 열어서 말하기를 시험할 수 없다. 대신 전체 화면으로 여는 실행기를 쓴다.

```bash
npm install --prefix tools/ink-web --ignore-scripts @yodaos-pkg/ink@0.20.1   # 처음 한 번 (약 18MB)
cd agent/server && venv/bin/python src/server.py                            # 시작 도우미 (맥북 백엔드)
python3 tools/hud_fullscreen.py                                             # http://127.0.0.1:8765/ 를 Chrome 에서 연다
```

확인한 것(실행기 + 녹음한 질문을 마이크로): Enter를 누르면 `연결 중`을 거쳐 `● 듣는 중`, SDK 상태 running/connected/running,
Agora 턴 기록에 인사말과 질문(1.58초)과 대답(3.8초, 말끝부터 응답까지 3.4초). 로봇 서버가 꺼져 있어 도구 호출은 빠졌다.

남은 것:

1. 안경이 접속하는 "시작 도우미"는 우분투 서버에 둔다(2026-12-06 사용자 결정). `robot/server.py`에 같은 세 경로가 있다.
   안경용 묶음은 `python3 tools/pack_glasses.py`로 만든다. 우분투 공개 주소와 토큰을 `agent/server/.env.local`에서 읽어
   묶음(`hud-glasses.aix`)에만 넣으므로 저장소의 `hud/config.js`는 `localhost` 그대로다.
   맥북 백엔드의 시작 도우미는 이 맥북의 시뮬레이터와 전체 화면 실행기가 쓴다.
2. 실제 안경에서의 동작. 위 확인은 브라우저용 런타임(Ink Web)에서 한 것이고, 안경은 다른 런타임이다.
   SDK 문서도 실기기 확인이 필요하다고 적고 있다.
3. Studio에 올린 버전은 말하기를 넣기 전 것이다. 다시 묶어 올려야 한다(`hud-glasses.aix`, SDK 포함 약 39KB).

안경에서 말하기가 끝내 안 되면 쓰는 예비 구조는 "안경은 HUD만, 음성은 노트북 브라우저"다(1단계 그대로).
