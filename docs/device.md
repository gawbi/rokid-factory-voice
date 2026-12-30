# 실기기 설치

[README](../README.md)에서 옮겨 온 문서다. 본문의 경로는 저장소 루트 기준이다.

## 3단계: 실기기 설치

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

Studio 쪽 절반은 해 두었다(2026-11-29): `hud/`를 묶은 `hud.aix`를 "New Agent > .aix Import"로 올렸고,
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

Studio(웹)에서 묶어 저장한 뒤, Hi Rokid 앱의 설정 > 개발자 옵션 > AIUI > "안경 리소스 업데이트"로 받는다.
안경이 Hi Rokid 앱과 연결돼 있어야 한다.

### 안경을 받은 날: 누가 무엇을 하나

사용자가 할 일(안경과 휴대폰을 손으로 만져야 하는 것만):

1. 안경을 충전하고 켠다.
2. 휴대폰에 Hi Rokid 앱을 설치하고 Rokid 계정으로 로그인한 뒤 안경과 블루투스로 연결한다.
3. 앱의 설정 > 개발자 옵션 > AIUI 메뉴가 보이는지 본다. 아이폰에서 안 보이면 안드로이드폰이 필요하다는 뜻이다.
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
| 어떤 케이블인가 | 공식 문서에 없다. 여러 사용자 글이 같은 말을 한다: 기본 자석 충전 케이블(3핀)은 충전만 되고, ADB에는 5핀 개발용 케이블이 필요하다. Rokid 해외 스토어의 "Rokid Glasses Prototype > Cable only"가 39.99달러, 배송 약 2주라는 글이 있다. 공식 케이블은 컴퓨터 쪽이 USB-A라서 맥북에는 USB-A to C 어댑터가 필요하다 |
| 안드로이드폰이 반드시 필요한가 | 필요하다고 본다. 행사 안내문이 준비물로 안드로이드폰을 적었다. Rokid 문서에는 명시가 없지만 `aix install`이 "휴대폰 업로드 결과"까지 확인한다고 적혀 있다 |
| 아이폰으로 되나 | 필요한 메뉴는 아이폰 앱에도 있다. 끝까지 된 사례는 찾지 못했다. App Store의 Hi Rokid 1.9.0 변경 내역에 "개발자 옵션 추가, AIUI Agent 디버깅 지원"이 있고(안경 시스템 1.21.009 이상 필요), 아이폰 사용자의 공개 문의(yodaos-project/AIUI#89)에 개발자 화면의 "Glasses ADB debugging"과 "AIUI Update glasses resource"가 적혀 있다. 다만 그 사용자는 중국 내수판 안경이라 내려받기에 실패했고 답을 받지 못했다. 행사 안내문은 안드로이드폰만 적었다 |
| 안경의 인터넷 | 와이파이가 꺼져 있으면 연결된 휴대폰 앱을 거쳐 나간다(공식 문서). 그래서 휴대폰 앱 연결은 어차피 필요할 가능성이 높다 |

결론(2026-11-29 사용자 결정): 아이폰으로 간다. 필요한 메뉴가 아이폰 앱에 있는 것까지는 확인됐다.
안내문이 안드로이드폰을 적은 이유는 모르므로, 하루 빌릴 수 있는 안드로이드폰이 있으면 보험으로 챙긴다.
맥북에는 USB-A 기기를 꽂을 어댑터(USB-A to C)를 챙긴다.

길 2(Studio + 휴대폰 앱)를 쓸 때 알려진 함정: 안경이 휴대폰 핫스팟에 물려 있으면 내려받기가 안 되고,
휴대폰과 안경을 같은 일반 와이파이에 두니 됐다는 한국 사용자 보고가 있다(yodaos-project/AIUI#70).
Studio에는 "New Agent > Import from local folder"로 `hud/` 폴더를 그대로 올릴 수 있다고 한다(같은 글).

행사 Discord에서 물을 것:

1. 안경을 현장에서 빌려주는가, 안경과 맥북을 잇는 케이블은 어떤 규격인가.
2. Agora 프로젝트에 duplex WHIP을 켜 줄 수 있는가(안경 안에서 음성을 돌리려면 필요).
3. Conversational AI Engine 크레딧을 주는가.
4. 미리 만든 코드와 환경을 어디까지 쓸 수 있는가.
5. 현장 네트워크에서 외부 터널(ngrok)을 쓸 수 있는가.
