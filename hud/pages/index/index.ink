<script def>
{
  "navigationBarTitleText": "공장",
  "target": "_blank"
}
</script>

<script setup>
import { createAgoraVoiceSession } from '@yodaos-pkg/agora-aiui-sdk/voice';
import config from '../../config.js';

const RETRY_MS = 5000;
const TALK = { off: '○ 말하기', starting: '연결 중', on: '● 듣는 중', error: '말하기 실패', card: '전체 화면에서 말하기' };

const CARGO = { loading: '싣는 중', loaded: '상자 실음', unloading: '내리는 중' };
const FIRE = { dispatched: '출동', spraying: '진화 중', returning: '진화 완료' };

let run = 0; // 화면을 떠나면 값이 바뀌어, 돌고 있던 읽기 반복이 스스로 끝난다
let lastAt = ''; // 로봇이 스테이션 사이에 있을 때(robot_at: null) 출발지를 보여 주려고 기억한다

// 서버 응답을 화면 값으로 바꾼다. 서버 응답 모양이 바뀌면 이 함수만 고친다.
function toView(s) {
  if (!s.connected) {
    return { stations: [], where: '-', state: '로봇 연결 끊김', alert: '', fire: '', offline: false };
  }
  if (s.robot_at) lastAt = s.robot_at;
  const incidents = s.incidents || {};
  const going = s.moving && s.target;
  return {
    stations: ['A', 'B', 'C'].map((name) => ({
      name,
      mark: name === s.robot_at ? 'here' : going && name === s.target ? 'goal' : '',
      alert: incidents[name] || '',
    })),
    where: going ? `${s.robot_at || lastAt} → ${s.target}` : s.robot_at || lastAt || '-',
    state: [s.halted ? '정지' : going ? '이동 중' : '대기', CARGO[s.cargo] || ''].filter(Boolean).join(' · '),
    alert: Object.keys(incidents).map((name) => `${name} ${incidents[name]}`).join(' · '),
    fire: s.fire ? `${s.fire.name} · ${FIRE[s.fire.phase] || s.fire.phase}` : '',
    offline: false,
  };
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// 말하기: 한 번에 대화 하나만 둔다. talkRun 은 시작 도중에 끄면 값이 바뀌어 그 시작을 버리게 한다.
let voice = null;
let agentId = null;
let talkRun = 0;
// 안경은 카드(_current)에서는 소리를 내지 못한다. 카드를 두 번 눌러 전체 화면(_blank)이 되어야 말할 수 있다.
let target = '';

async function helper(path, body) {
  const res = await fetch(`${config.helperURL}${path}`, {
    method: 'POST',
    timeout: 20000, // 안경의 기본 5초로는 에이전트를 켜는 요청이 끊길 수 있다
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${config.helperToken}`,
      'ngrok-skip-browser-warning': '1',
    },
    body: JSON.stringify(body || {}),
  });
  if (!res.ok) throw new Error(`${path} ${res.status}`);
  return res.json();
}

export default {
  data: {
    stations: [],
    where: '-',
    state: '연결 중',
    alert: '',
    fire: '',
    offline: false,
    talk: 'off',
    talkLabel: TALK.off,
  },

  onShow() {
    this.watch(++run);
  },
  onHide() {
    run++;
    this.stopTalk();
  },
  onUnload() {
    run++;
    this.stopTalk();
  },

  // 안경 다리를 한 번 누르면(Enter) 말하기를 켜고 끈다. 기본 동작(탐색 모드 진입)은 막는다.
  onKeyUp(event) {
    if (event.code !== 'Enter') return;
    event.preventDefault();
    this.toggleTalk();
  },
  onTargetChanged(next) {
    target = next;
    if (next !== '_blank') this.stopTalk();
    else if (this.data.talk === 'card') this.showTalk('off');
  },
  toggleTalk() {
    if (target === '_current') return this.showTalk('card');
    if (['off', 'error', 'card'].includes(this.data.talk)) this.startTalk();
    else this.stopTalk();
  },
  showTalk(talk) {
    this.setData({ talk, talkLabel: TALK[talk] });
  },

  // 순서: 연결 정보 받기 → 안경의 소리 연결 → 에이전트 켜기. 소리가 먼저 이어져야 인사말을 놓치지 않는다.
  async startTalk() {
    const mine = ++talkRun;
    this.showTalk('starting');
    try {
      const c = await helper('/whip_credentials');
      if (mine !== talkRun) return;
      const session = createAgoraVoiceSession({
        connection: { baseURL: c.base_url, channel: c.channel_name, uid: c.uid, token: c.token },
        timeout: 30000,
        microphoneMode: config.microphoneMode,
      });
      voice = session;
      session.addEventListener('statechange', () => {
        // 대화 도중 연결이 끊기면 SDK가 failed 로 알려 준다
        if (voice === session && session.getState().lifecycle === 'failed') this.failTalk(session.getState().error);
      });
      await session.start();
      if (mine !== talkRun) return;
      const started = await helper('/startAgent', {
        channelName: c.channel_name,
        rtcUid: c.agent_uid,
        userUid: Number(c.uid),
        stringUid: true,
      });
      agentId = started.data.agent_id;
      if (mine !== talkRun) return this.stopTalk(); // 켜는 사이에 사용자가 껐다
      this.showTalk('on');
    } catch (e) {
      if (mine === talkRun) this.failTalk(e);
    }
  },
  async failTalk(error) {
    console.error('talk', error);
    await this.stopTalk();
    this.showTalk('error');
  },
  async stopTalk() {
    talkRun++;
    const session = voice;
    const id = agentId;
    voice = null;
    agentId = null;
    this.showTalk('off');
    // 에이전트는 켜져 있는 동안 요금이 드므로, 소리 연결을 닫는 것과 따로 반드시 끈다
    if (id) helper('/stopAgent', { agentId: id }).catch((e) => console.error('stopAgent', e));
    if (session) await session.stop().catch((e) => console.error('voice.stop', e));
  },

  // 서버는 ?since=<직전 version> 요청을 상태가 바뀔 때까지(최대 25초) 붙잡았다가 답한다.
  // 그래서 변화는 바로 오고, 가만히 있을 때는 요청 수가 적다(ngrok 무료 한도 월 20,000건).
  async watch(mine) {
    let version = '';
    while (mine === run) {
      try {
        const res = await fetch(`${config.statusURL}?since=${version}`, {
          // 서버가 최대 25초 붙잡으므로 그보다 길게 둔다. AIUI의 fetch 옵션(공식 문서)이고,
          // 안 주면 안경에서 5초에 끊긴다는 보고가 있다(yodaos-project/AIUI#74). 브라우저는 무시한다.
          timeout: 35000,
          headers: {
            Authorization: `Bearer ${config.statusToken}`,
            'ngrok-skip-browser-warning': '1',
          },
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const status = await res.json();
        version = status.version || '';
        if (mine === run) this.setData(toView(status));
        // version 이 없는 서버라면 곧바로 다시 묻게 되므로 쉬었다 간다
        if (!version) await sleep(RETRY_MS);
      } catch (e) {
        console.error('status', e);
        if (mine === run) this.setData({ offline: true });
        await sleep(RETRY_MS);
      }
    }
  },
};
</script>

<page>
  <view class="hud">
    <view ink:if="{{ fire }}" class="fire">
      <text class="fire-title">화재</text>
      <text class="fire-text">{{ fire }}</text>
    </view>

    <view class="track">
      <view ink:for="{{ stations }}" ink:key="name" class="station {{ item.mark }}">
        <text class="name">{{ item.name }}</text>
        <text ink:if="{{ item.alert }}" class="flag">!</text>
      </view>
    </view>

    <text class="where">{{ where }}</text>
    <text class="state">{{ state }}</text>

    <view ink:if="{{ alert }}" class="alert">
      <text class="alert-text">! {{ alert }}</text>
    </view>
    <text ink:if="{{ offline }}" class="offline">연결 끊김</text>

    <button class="talk {{ talk }}" bindtap="toggleTalk">{{ talkLabel }}</button>
  </view>
</page>

<style>
.hud {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100vh;
  padding: 12px 16px;
  box-sizing: border-box;
}

/* 화재는 다른 표시보다 위에, 가장 굵은 테두리로 둔다 */
.fire {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 12px;
  padding: 4px 18px;
  border: 3px solid #40ff5e;
  border-radius: 8px;
}

.fire-title {
  color: #40ff5e;
  font-size: 28px;
  line-height: 34px;
}

.fire-text {
  color: #40ff5e;
  font-size: 20px;
  line-height: 26px;
}

.track {
  display: flex;
  flex-direction: row;
  justify-content: center;
  margin-bottom: 12px;
}

.station {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 40px;
  margin: 0 14px;
  border: 1px solid rgba(64, 255, 94, 0.24);
  border-radius: 8px;
  box-sizing: border-box;
}

/* 현재 위치는 굵은 테두리, 목적지는 중간 밝기 테두리로 구분한다 */
.station.here {
  border: 3px solid #40ff5e;
}

.station.goal {
  border: 1px solid rgba(64, 255, 94, 0.72);
}

.name {
  color: rgba(64, 255, 94, 0.72);
  font-size: 20px;
  line-height: 24px;
}

.station.here .name {
  color: #40ff5e;
}

.flag {
  color: #40ff5e;
  font-size: 20px;
  line-height: 24px;
  margin-left: 4px;
}

.where {
  color: #40ff5e;
  font-size: 48px;
  line-height: 54px;
  text-align: center;
}

.state {
  color: rgba(64, 255, 94, 0.72);
  font-size: 24px;
  line-height: 32px;
  text-align: center;
}

.alert {
  margin-top: 14px;
  padding: 4px 14px;
  border: 2px solid #40ff5e;
  border-radius: 8px;
}

.alert-text {
  color: #40ff5e;
  font-size: 24px;
  line-height: 32px;
}

/* 말하기 표시는 구석에 작게 둔다. 켜진 상태는 채운 점(●)과 굵은 테두리로도 구분된다. */
.talk {
  position: absolute;
  right: 16px;
  bottom: 12px;
  padding: 2px 12px;
  border: 1px solid rgba(64, 255, 94, 0.48);
  border-radius: 16px;
  color: rgba(64, 255, 94, 0.72);
  font-size: 16px;
  line-height: 24px;
}

.talk.on {
  border: 2px solid #40ff5e;
  color: #40ff5e;
}

.talk.error,
.talk.card {
  border: 2px solid #40ff5e;
  color: #40ff5e;
}

.offline {
  margin-top: 10px;
  color: rgba(64, 255, 94, 0.72);
  font-size: 18px;
  line-height: 24px;
}
</style>
