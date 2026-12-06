// 안경 앱이 접속하는 곳. 아래는 맥북의 시뮬레이터에서 쓰는 값이다.
// 실제 안경에 넣을 때는 안경이 닿는 공개 HTTPS 주소와 토큰으로 바꾼다(안경은 localhost에 닿지 못한다).
export default {
  // 처음 언어: 'en', 'zh', 'ko'. 안경에서는 다리를 쓸어 넘겨 바꾼다. 말하기도 이 언어로 시작한다.
  language: 'en',

  // 로봇 상태: GET <statusURL>?since=<version>
  statusURL: 'http://localhost:8000/status',
  statusToken: '',

  // 시작 도우미: 말하기를 시작할 때 연결 정보를 주고 Agora 에이전트를 켜고 끈다
  helperURL: 'http://localhost:8000',
  helperToken: '',

  // 안경은 스피커와 마이크가 가까워서, 에이전트가 말하는 동안 마이크를 쉬게 한다.
  // 이어폰을 쓰거나 메아리 제거가 되는 기기라면 'full-duplex'로 바꿔 말 도중에 끼어들 수 있다.
  microphoneMode: 'half-duplex',
};
