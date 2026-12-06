<script def>
{
  "navigationBarTitleText": "공장",
  "target": "_blank"
}
</script>

<script setup>
import { createAgoraVoiceSession } from '../../lib/agora-aiui/voice.js';
import config from '../../config.js';

const RETRY_MS = 5000;
// 화면 글자. 처음 언어는 config.language 이고, 안경 다리를 쓸어 넘기면 다음 언어로 바뀐다.
// hint 는 자막이 없을 때 그 자리에 띄우는 안내다.
const TEXT = {
  ko: {
    code: '한국어',
    talk: { off: '말하기', starting: '연결 중', on: '듣는 중', error: '말하기 실패', card: '전체 화면에서 말하기' },
    hint: {
      off: '누르면 말하기 · 쓸어 넘기면 언어 변경',
      starting: '연결하는 중입니다',
      on: '말씀하세요',
      error: '연결하지 못했습니다. 다시 눌러 주세요',
      card: '카드를 두 번 눌러 전체 화면으로 여세요',
    },
    conn: { ok: '연결됨', robot: '로봇 연결 끊김', server: '서버 연결 끊김', wait: '연결 중' },
    state: { halt: '정지', move: '이동 중', idle: '대기' },
    cargo: { loading: '싣는 중', loaded: '상자 실음', unloading: '내리는 중' },
    role: { A: '대기', B: '싣기', C: '내리기' },
    end: { done: '완료', stopped: '중단', cancelled: '취소' },
    fire: { waiting: '출동 승인 대기', dispatched: '출동', spraying: '진화 중', returning: '진화 완료' },
    robot: {},
    kind: {},
    label: { where: '위치', order: '주문', step1: 'B 싣기', step2: 'C 내리기', running: '진행 중', fire: '화재', me: '나', ai: 'AI',
      stop: '쓸면 정지', stopHint: '누르면 말하기 · 쓸어 넘기면 정지', stopSent: '정지 보냄', stopFailed: '정지 실패',
      send: '누르면 출동', sendHint: '안경 다리를 누르면 소방 로봇 출동', sendSent: '출동 보냄', sendFailed: '출동 실패' },
  },
  en: {
    code: 'EN',
    talk: { off: 'TALK', starting: 'CONNECTING', on: 'LISTENING', error: 'TALK FAILED', card: 'OPEN FULL SCREEN' },
    hint: {
      off: 'Press to talk · Swipe for language',
      starting: 'Connecting',
      on: 'Listening. Go ahead',
      error: 'Could not connect. Press again',
      card: 'Double-press the card to open full screen',
    },
    conn: { ok: 'CONNECTED', robot: 'ROBOT OFFLINE', server: 'SERVER OFFLINE', wait: 'CONNECTING' },
    state: { halt: 'STOPPED', move: 'MOVING', idle: 'IDLE' },
    cargo: { loading: 'LOADING', loaded: 'BOX ON BOARD', unloading: 'UNLOADING' },
    role: { A: 'HOME', B: 'LOAD', C: 'UNLOAD' },
    end: { done: 'DONE', stopped: 'STOPPED', cancelled: 'CANCELLED' },
    fire: { waiting: 'CONFIRM DISPATCH', dispatched: 'RESPONDING', spraying: 'EXTINGUISHING', returning: 'FIRE OUT' },
    // 서버가 주는 로봇 이름과 이상 상황 종류는 한국어라서 여기서 옮긴다
    robot: { amr: 'TRANSPORT ROBOT', load_arm: 'ARM AT B', unload_arm: 'ARM AT C' },
    kind: { 정체: 'JAM', 고장: 'FAULT' },
    label: { where: 'LOCATION', order: 'ORDER', step1: 'LOAD AT B', step2: 'UNLOAD AT C', running: 'IN PROGRESS', fire: 'FIRE', me: 'YOU', ai: 'AI',
      stop: 'SWIPE = STOP', stopHint: 'Press to talk · Swipe to STOP', stopSent: 'STOP SENT', stopFailed: 'STOP FAILED',
      send: 'PRESS = DISPATCH', sendHint: 'Press the temple to send the fire robot', sendSent: 'DISPATCH SENT', sendFailed: 'DISPATCH FAILED' },
  },
  zh: {
    code: '中文',
    talk: { off: '语音', starting: '连接中', on: '聆听中', error: '语音失败', card: '请打开全屏' },
    hint: {
      off: '按下说话 · 滑动切换语言',
      starting: '正在连接',
      on: '请讲',
      error: '连接失败，请再按一次',
      card: '双击卡片进入全屏',
    },
    conn: { ok: '已连接', robot: '机器人离线', server: '服务器离线', wait: '连接中' },
    state: { halt: '已停止', move: '移动中', idle: '待命' },
    cargo: { loading: '装货中', loaded: '已载货', unloading: '卸货中' },
    role: { A: '待命', B: '装货', C: '卸货' },
    end: { done: '完成', stopped: '已中断', cancelled: '已取消' },
    fire: { waiting: '等待确认出动', dispatched: '消防出动', spraying: '灭火中', returning: '已扑灭' },
    robot: { amr: '运输机器人', load_arm: 'B站机械臂', unload_arm: 'C站机械臂' },
    kind: { 정체: '拥堵', 고장: '故障' },
    label: { where: '位置', order: '订单', step1: 'B 装货', step2: 'C 卸货', running: '进行中', fire: '火灾', me: '我', ai: 'AI',
      stop: '滑动停止', stopHint: '按下说话 · 滑动停止', stopSent: '已发送停止', stopFailed: '停止失败',
      send: '按下出动', sendHint: '按下镜腿派出消防机器人', sendSent: '已发送出动', sendFailed: '出动失败' },
  },
};
const LANGUAGES = ['en', 'zh', 'ko'];
let language = LANGUAGES.includes(config.language) ? config.language : 'en';
let T = TEXT[language];
let lastStatus = null; // 언어를 바꿨을 때 같은 상태를 새 글자로 다시 그리려고 둔다
const STATIONS = ['A', 'B', 'C'];

let run = 0; // 화면을 떠나면 값이 바뀌어, 돌고 있던 읽기 반복이 스스로 끝난다
let lastAt = ''; // 로봇이 스테이션 사이에 있을 때(robot_at: null) 출발지를 보여 주려고 기억한다
let trip = ''; // 지금 가고 있는 구간('ab', 'bc' …). 사이에서 멈춰도 남겨 두어 표시를 그 구간 가운데에 둔다
let paused = false; // 구간 가운데에 멈춰 있었는지. 다시 출발하면 처음이 아니라 가운데에서 이어 그린다
let lastOrder = ''; // 직전에 본 주문 단계. 주문이 끝났는지 끊겼는지 가려내는 데 쓴다
let orderEnd = ''; // 끝난 주문의 결과: 'done', 'stopped', 'cancelled'

// 서버 응답을 화면 값으로 바꾼다. 서버 응답 모양이 바뀌면 이 함수만 고친다.
function toView(s) {
  if (!s.connected) {
    return {
      conn: 'off', connLabel: T.conn.robot, where: '-', state: '', stateKind: 'none', cargo: '',
      stations: STATIONS.map((name) => ({ name, role: T.role[name], cls: '', flag: '' })),
      marker: 'none', segAB: '', segBC: '', showOrder: false, alert: '', fire: '',
      hasUser: false, hasAgent: false, noTalk: true, swipe: '', swipeCls: '', swipeLabel: '', swipeHint: '',
    };
  }
  const at = s.robot_at || '';
  if (at) lastAt = at;
  const going = Boolean(s.moving && s.target && s.target !== at);
  const incidents = s.incidents || {};
  const kind = (name) => T.kind[incidents[name]] || incidents[name];

  // 로봇 표시: 서 있으면 그 스테이션, 가는 중이면 구간을 따라 움직이고, 사이에서 멈추면 구간 가운데
  let marker = 'none';
  if (at && !going) {
    trip = '';
    paused = false;
    marker = `at-${at.toLowerCase()}`;
  } else if (going && lastAt && lastAt !== s.target) {
    const next = (lastAt + s.target).toLowerCase();
    marker = `${paused && next === trip ? 're' : 'go'}-${next}`;
    if (next !== trip) paused = false;
    trip = next;
  } else if (trip) {
    if (!going) paused = true;
    marker = `mid-${trip}`;
  }
  const span = trip && marker !== 'none' && !marker.startsWith('at-') ? trip : '';

  // 주문: 진행 중이면 단계를, 끝났으면 어떻게 끝났는지를 남긴다. 주문 없이 이동을 시작하면 지운다
  if (s.order) {
    lastOrder = s.order;
    orderEnd = '';
  } else if (lastOrder && !orderEnd) {
    orderEnd = s.fire ? 'cancelled' : s.halted ? 'stopped' : lastOrder === 'deliver' ? 'done' : '';
    if (!orderEnd) lastOrder = '';
  } else if (orderEnd && going) {
    lastOrder = '';
    orderEnd = '';
  }
  const phase = s.order || lastOrder;
  const ended = !s.order && orderEnd;
  const step = (now, done) => (ended ? (orderEnd === 'done' ? 'done' : 'off') : now ? 'now' : done ? 'done' : '');

  const talk = s.talk || {};
  // 운반 로봇에 불이 나면 서버가 그 자리에 세운다. 그때는 대기가 아니라 정지로 보여 준다
  const stateKind = s.halted || (s.fire && s.fire.robot === 'amr') ? 'halt' : going ? 'move' : 'idle';
  // 손짓이 하는 일: 불이 나서 출동 승인을 기다리면 누르기와 쓸기가 모두 출동('send')이다. 로봇이 가는 중이거나
  // 주문 중이면 쓸기가 비상 정지('stop'), 그 밖에는 쓸기가 언어 바꾸기('')다
  const swipe = s.fire && s.fire.phase === 'waiting' ? 'send' : Boolean(going || s.order) && !s.halted ? 'stop' : '';
  return {
    swipe,
    swipeCls: swipe ? 'stop' : '',
    swipeLabel: swipe ? T.label[swipe] : '',
    swipeHint: swipe ? T.label[`${swipe}Hint`] : '',
    conn: 'ok',
    connLabel: T.conn.ok,
    where: going
      ? `${lastAt && lastAt !== s.target ? `${lastAt} ` : ''}→ ${s.target}` // 떠났던 곳으로 되돌아갈 때 "A → A"가 되지 않게
      : at || (trip ? `${trip[0].toUpperCase()} → ${trip[1].toUpperCase()}` : lastAt || '-'),
    state: T.state[stateKind],
    stateKind,
    cargo: T.cargo[s.cargo] || '',
    stations: STATIONS.map((name) => ({
      name,
      role: T.role[name],
      cls: name === at ? 'here' : going && name === s.target ? 'goal' : '',
      flag: incidents[name] ? kind(name) : '',
    })),
    marker,
    segAB: span.includes('a') ? 'on' : '',
    segBC: span.includes('c') ? 'on' : '',
    showOrder: Boolean(phase) && !s.fire,
    step1: step(phase === 'pickup', phase === 'deliver'),
    step2: step(phase === 'deliver', false),
    orderNote: ended ? T.end[orderEnd] : T.label.running,
    alert: Object.keys(incidents).map((name) => `${name} ${kind(name)}`).join(' · '),
    fire: s.fire ? `${T.robot[s.fire.robot] || s.fire.name} · ${T.fire[s.fire.phase] || s.fire.phase}` : '',
    hasUser: Boolean(talk.user),
    hasAgent: Boolean(talk.agent),
    noTalk: !(talk.user || talk.agent),
    talkUser: talk.user || '',
    talkAgent: talk.agent || '',
  };
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// 말하기: 한 번에 대화 하나만 둔다. talkRun 은 시작 도중에 끄면 값이 바뀌어 그 시작을 버리게 한다.
let voice = null;
let agentId = null;
let talkRun = 0;
// 안경은 카드(_current)에서는 소리를 내지 못한다. 카드를 두 번 눌러 전체 화면(_blank)이 되어야 말할 수 있다.
let target = '';
// 비상 정지를 보낸 뒤 잠깐은 쓸어 넘기기를 버린다. 정지 직후의 손짓이 언어 바꾸기로 넘어가지 않게 한다.
let swipeQuietUntil = 0;
// 안경 다리를 한 번 눌러도 신호가 여럿 온다: 키 신호(GlobalHook, Enter)에 더해 버튼 tap 도 함께 온다
// (실제 안경에서 2026-12-06 확인, 주최 측 예제도 같은 이유로 막는다). 하나를 처리한 뒤 1초 동안은 다음 신호를 버린다.
let quietUntil = 0;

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

// 쓸어서 하는 일(비상 정지 stop_all, 소방 로봇 출동 dispatch_fire_robot): 음성과 에이전트를 거치지 않고 MCP 서버의
// 도구를 바로 부른다. 서버가 준비 절차 없이 한 번의 요청을 받는 것을 2026-12-06에 확인했다.
// 됐는지는 /status(halted, fire.phase)로 화면에 나타난다.
async function callTool(name) {
  const res = await fetch(`${config.helperURL}/mcp`, {
    method: 'POST',
    timeout: 8000,
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json, text/event-stream',
      Authorization: `Bearer ${config.helperToken}`,
      'ngrok-skip-browser-warning': '1',
    },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name, arguments: {} } }),
  });
  if (!res.ok) throw new Error(`${name} ${res.status}`);
  // 없는 도구이거나 도구가 실패하면 HTTP 는 200 이고 답 안에 표시가 온다
  const answer = await res.json();
  if (answer.error || (answer.result && answer.result.isError)) throw new Error(`${name} refused`);
}

export default {
  data: {
    L: T.label,
    langLabel: T.code,
    conn: 'wait',
    connLabel: T.conn.wait,
    where: '-',
    state: '',
    stateKind: 'none',
    cargo: '',
    stations: [],
    marker: 'none',
    segAB: '',
    segBC: '',
    showOrder: false,
    step1: '',
    step2: '',
    orderNote: '',
    alert: '',
    fire: '',
    hasUser: false,
    hasAgent: false,
    noTalk: true,
    talkUser: '',
    talkAgent: '',
    hint: T.hint.off,
    swipe: '',
    swipeCls: '',
    swipeLabel: '',
    swipeHint: '',
    swipeNote: '',
    talk: 'off',
    talkLabel: T.talk.off,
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

  // 안경 다리를 한 번 누르면 말하기를 켜고 끈다. 신호 처리 방식은 주최 측 공식 예제(rokid-agora-seoul-guide)를 따랐다.
  onKeyUp(event) {
    const idle = ['off', 'error', 'card'].includes(this.data.talk);
    if (event.code === 'Backspace') {
      // 대화 중에 뒤로 가면, 화면이 닫히기 전에 에이전트부터 끈다(켜 두면 요금이 계속 든다)
      if (idle || typeof window === 'undefined' || typeof window.close !== 'function') return;
      event.preventDefault();
      this.stopTalk().then(() => window.close());
      return;
    }
    if (event.code === 'ArrowUp' || event.code === 'ArrowDown') {
      event.preventDefault(); // 기본 동작(화면 넘기기) 대신 정지하거나 언어를 바꾼다
      if (Date.now() < swipeQuietUntil) return;
      if (this.data.swipe) this.swipeAction(this.data.swipe);
      else this.nextLanguage(event.code === 'ArrowUp' ? -1 : 1);
      return;
    }
    // 누르기는 기기에 따라 Enter 로도 GlobalHook 으로도 온다. GlobalHook 은 다른 손짓에도 오므로 켤 때만 받는다.
    if (event.code !== 'Enter' && !(event.code === 'GlobalHook' && idle)) return;
    if (event.code === 'Enter') event.preventDefault(); // 기본 동작(탐색 모드 진입)을 막는다
    this.toggleTalk();
  },
  onTargetChanged(next) {
    target = next;
    if (next !== '_blank') this.stopTalk();
    else if (this.data.talk === 'card') this.showTalk('off');
  },
  // kind: 'stop'(비상 정지) 또는 'send'(소방 로봇 출동)
  async swipeAction(kind) {
    swipeQuietUntil = Date.now() + 2000;
    this.setData({ swipeNote: T.label[`${kind}Sent`] });
    try {
      await callTool(kind === 'send' ? 'dispatch_fire_robot' : 'stop_all');
    } catch (e) {
      console.error('swipe', kind, e);
      swipeQuietUntil = 0; // 실패하면 곧바로 다시 쓸 수 있어야 한다
      this.setData({ swipeNote: T.label[`${kind}Failed`] });
    }
    await sleep(2000);
    this.setData({ swipeNote: '' });
  },
  // 화면 글자를 다음 언어로 바꾼다. 대화 중이었으면 새 언어로 다시 시작한다(에이전트의 듣는 언어는 켤 때 정해진다).
  async nextLanguage(step) {
    language = LANGUAGES[(LANGUAGES.indexOf(language) + step + LANGUAGES.length) % LANGUAGES.length];
    T = TEXT[language];
    const talking = ['starting', 'on'].includes(this.data.talk);
    const talk = talking ? 'off' : this.data.talk;
    this.setData({
      L: T.label,
      langLabel: T.code,
      talk,
      talkLabel: T.talk[talk],
      hint: T.hint[talk],
      ...(lastStatus ? toView(lastStatus) : { connLabel: T.conn[this.data.conn === 'wait' ? 'wait' : 'server'] }),
    });
    if (talking) {
      await this.stopTalk();
      this.startTalk();
    }
  },
  toggleTalk() {
    // 키 신호로 오든 버튼 tap 으로 오든 여기서 한 번만 받는다. 따로 막으면 한 번 누른 것이 켜기와 끄기로 두 번 처리된다
    if (Date.now() < quietUntil) return;
    quietUntil = Date.now() + 1000;
    // 출동 승인을 기다리는 동안에는 누르기가 말하기 켜고 끄기가 아니라 승인이다. 말로 승인이 안 될 때를 위한 길이다
    if (this.data.swipe === 'send') return this.swipeAction('send');
    if (target === '_current') return this.showTalk('card');
    if (['off', 'error', 'card'].includes(this.data.talk)) this.startTalk();
    else this.stopTalk();
  },
  showTalk(talk) {
    this.setData({ talk, talkLabel: T.talk[talk], hint: T.hint[talk] });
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
        language, // 에이전트가 듣고 말할 언어: en, zh, ko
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
    // 에이전트는 켜져 있는 동안 요금이 드므로, 소리 연결을 닫는 것과 따로 반드시 끈다. 둘 다 끝날 때까지 기다린다
    await Promise.all([
      id ? helper('/stopAgent', { agentId: id }).catch((e) => console.error('stopAgent', e)) : null,
      session ? session.stop().catch((e) => console.error('voice.stop', e)) : null,
    ]);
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
        lastStatus = status;
        if (mine === run) this.setData(toView(status));
        // version 이 없는 서버라면 곧바로 다시 묻게 되므로 쉬었다 간다
        if (!version) await sleep(RETRY_MS);
      } catch (e) {
        console.error('status', e);
        if (mine === run) this.setData({ conn: 'off', connLabel: T.conn.server });
        await sleep(RETRY_MS);
      }
    }
  },
};
</script>

<page>
  <view class="hud">
    <view class="top">
      <view class="conn">
        <view class="dot {{ conn }}"></view>
        <text class="conn-label">{{ connLabel }}</text>
        <view class="lang {{ swipeCls }}"><text class="lang-text {{ swipeCls }}">{{ swipeNote ? swipeNote : swipeLabel ? swipeLabel : langLabel }}</text></view>
      </view>
      <view class="top-right">
        <view ink:if="{{ alert }}" class="alert">
          <text class="alert-text">! {{ alert }}</text>
        </view>
        <button class="talk {{ talk }}" bindtap="toggleTalk">
          <view class="dot {{ talk }}"></view>
          <text class="talk-label">{{ talkLabel }}</text>
        </button>
      </view>
    </view>
    <view class="rule"></view>

    <view ink:if="{{ fire }}" class="fire">
      <view class="bang"><text class="bang-mark">!</text></view>
      <text class="fire-title">{{ L.fire }}</text>
      <text class="fire-text">{{ fire }}</text>
    </view>

    <view class="main">
      <view class="where-box">
        <text class="label">{{ L.where }}</text>
        <text class="where">{{ where }}</text>
      </view>
      <view class="state-box">
        <view class="state-row">
          <view class="mark {{ stateKind }}"></view>
          <text class="state">{{ state }}</text>
        </view>
        <text class="cargo">{{ cargo }}</text>
      </view>
    </view>

    <view class="track">
      <view class="line"></view>
      <view class="seg ab {{ segAB }}"></view>
      <view class="seg bc {{ segBC }}"></view>
      <view class="node a"></view>
      <view class="node b"></view>
      <view class="node c"></view>
      <view class="robot {{ marker }}"></view>
    </view>
    <view class="stations">
      <view ink:for="{{ stations }}" ink:key="name" class="station {{ item.name }} {{ item.cls }}">
        <view class="station-head">
          <text class="station-name">{{ item.name }}</text>
          <text ink:if="{{ item.flag }}" class="station-flag">! {{ item.flag }}</text>
        </view>
        <text class="station-role">{{ item.role }}</text>
      </view>
    </view>

    <view ink:if="{{ showOrder }}" class="order">
      <text class="label order-label">{{ L.order }}</text>
      <view class="step {{ step1 }}">
        <view class="pip {{ step1 }}"></view>
        <text class="step-text">{{ L.step1 }}</text>
      </view>
      <view class="link {{ step1 }}"></view>
      <view class="step {{ step2 }}">
        <view class="pip {{ step2 }}"></view>
        <text class="step-text">{{ L.step2 }}</text>
      </view>
      <text class="order-note">{{ orderNote }}</text>
    </view>

    <view class="rule low"></view>
    <view class="log">
      <view ink:if="{{ hasUser }}" class="say">
        <text class="who">{{ L.me }}</text>
        <text class="said user">{{ talkUser }}</text>
      </view>
      <view ink:if="{{ hasAgent }}" class="say">
        <text class="who">{{ L.ai }}</text>
        <text class="said agent">{{ talkAgent }}</text>
      </view>
      <text ink:if="{{ noTalk }}" class="hint">{{ swipeHint ? swipeHint : hint }}</text>
    </view>
  </view>
</page>

<style>
/* Rokid 초록 단색 화면 규칙(AIUI skills/aiui-dev/references/design/monochrome-green.md)을 따른다.
   가는 선과 여백으로 나누고, 밝기는 100 / 72 / 48 / 24 / 12 / 6 % 여섯 단계만 쓴다. 상태는 밝기만이 아니라 모양과 글자로도 구분한다. */
.hud {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100vh;
  padding: 12px 16px;
  box-sizing: border-box;
  font-family: sans-serif;
}

.label {
  color: rgba(64, 255, 94, 0.48);
  font-size: 13px;
  line-height: 16px;
}

.rule {
  height: 1px;
  margin: 8px 0 10px;
  background-color: rgba(64, 255, 94, 0.24);
}

/* 자막 칸은 화면 맨 아래에 붙인다. 주문 줄이나 화재 칸이 생기고 없어져도 자리가 바뀌지 않는다 */
.rule.low {
  margin: auto 0 8px;
}

/* 맨 윗줄: 연결 상태, 이상 상황, 말하기 */
.top {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  height: 28px;
}

.conn {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

/* 점: 채워져 있으면 켜짐, 비어 있으면 꺼짐 */
.dot {
  width: 8px;
  height: 8px;
  border: 1px solid rgba(64, 255, 94, 0.48);
  border-radius: 9999px;
  box-sizing: border-box;
}

.dot.ok,
.dot.on {
  border-color: #40ff5e;
  background-color: #40ff5e;
}

.dot.starting {
  border-color: #40ff5e;
  animation: beat 900ms ease-in-out infinite;
}

.conn-label {
  color: rgba(64, 255, 94, 0.48);
  font-size: 13px;
  line-height: 16px;
}

/* 지금 언어. 쓸어 넘기면 바뀐다 */
.lang {
  margin-left: 4px;
  padding: 1px 6px;
  border: 1px solid rgba(64, 255, 94, 0.24);
  border-radius: 4px;
}

.lang-text {
  color: rgba(64, 255, 94, 0.72);
  font-size: 12px;
  line-height: 16px;
}

/* 쓸면 정지일 때: 테두리를 밝게, 글자를 가장 밝게 해서 언어 표시와 구별한다 */
.lang.stop {
  border: 1px solid #40ff5e;
}

.lang-text.stop {
  color: #40ff5e;
}

.top-right {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.alert {
  padding: 2px 8px;
  border: 1px dashed rgba(64, 255, 94, 0.72);
  border-radius: 4px;
}

.alert-text {
  color: #40ff5e;
  font-size: 14px;
  line-height: 18px;
}

.talk {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  height: 26px;
  padding: 0 10px;
  border: 1px solid rgba(64, 255, 94, 0.48);
  border-radius: 4px;
  background-color: transparent;
  box-sizing: border-box;
}

.talk-label {
  color: rgba(64, 255, 94, 0.72);
  font-size: 13px;
  line-height: 18px;
}

.talk.on {
  border-color: rgba(64, 255, 94, 0.72);
  background-color: rgba(64, 255, 94, 0.12);
}

.talk.on .talk-label {
  color: #40ff5e;
}

.talk.error,
.talk.card {
  border: 1px dashed rgba(64, 255, 94, 0.72);
}

.talk.error .talk-label,
.talk.card .talk-label {
  color: #40ff5e;
}

/* 화재: 점선 테두리, 느낌표, 글자, 깜박임으로 겹쳐 알린다 */
.fire {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  padding: 6px 10px;
  border: 1px dashed #40ff5e;
  border-radius: 4px;
  background-color: rgba(64, 255, 94, 0.06);
  animation: beat 900ms ease-in-out infinite;
}

.bang {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border: 1px solid #40ff5e;
  border-radius: 9999px;
  box-sizing: border-box;
}

.bang-mark {
  color: #40ff5e;
  font-size: 14px;
  line-height: 18px;
  font-weight: 500;
}

.fire-title {
  color: #40ff5e;
  font-size: 18px;
  line-height: 22px;
  font-weight: 500;
}

.fire-text {
  color: rgba(64, 255, 94, 0.72);
  font-size: 15px;
  line-height: 22px;
}

/* 가운데: 지금 위치가 이 화면에서 가장 밝고 큰 값이다 */
.main {
  display: flex;
  flex-direction: row;
  align-items: flex-end;
  justify-content: space-between;
}

.where-box {
  display: flex;
  flex-direction: column;
}

.where {
  color: #40ff5e;
  font-size: 48px;
  line-height: 54px;
  font-weight: 500;
}

.state-box {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  padding-bottom: 4px;
}

.state-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.state {
  color: rgba(64, 255, 94, 0.72);
  font-size: 22px;
  line-height: 28px;
  font-weight: 500;
}

/* 상태 모양: 빈 원은 대기, 채운 원은 이동 중, 채운 네모는 정지 */
.mark {
  width: 10px;
  height: 10px;
  border: 1px solid rgba(64, 255, 94, 0.48);
  border-radius: 9999px;
  box-sizing: border-box;
}

.mark.none {
  display: none;
}

.mark.move {
  border-color: #40ff5e;
  background-color: #40ff5e;
}

.mark.halt {
  border-color: #40ff5e;
  border-radius: 0;
  background-color: #40ff5e;
}

.cargo {
  height: 18px;
  color: rgba(64, 255, 94, 0.48);
  font-size: 14px;
  line-height: 18px;
}

/* 선로: 스테이션은 448px 너비에서 x = 8, 224, 440 에 있다 */
.track {
  position: relative;
  height: 20px;
  margin-top: 16px;
}

.line {
  position: absolute;
  left: 8px;
  top: 10px;
  width: 432px;
  height: 1px;
  background-color: rgba(64, 255, 94, 0.24);
}

.seg {
  position: absolute;
  top: 10px;
  width: 216px;
  height: 1px;
}

.seg.ab {
  left: 8px;
}

.seg.bc {
  left: 224px;
}

.seg.on {
  background-color: rgba(64, 255, 94, 0.72);
}

.node {
  position: absolute;
  top: 6px;
  width: 9px;
  height: 9px;
  border: 1px solid rgba(64, 255, 94, 0.48);
  border-radius: 9999px;
  background-color: #000000;
  box-sizing: border-box;
}

.node.a {
  left: 4px;
}

.node.b {
  left: 220px;
}

.node.c {
  left: 436px;
}

/* 로봇 표시. 가는 중에는 구간을 92%까지 따라가다가 도착 소식이 오면 스테이션에 선다 */
.robot {
  position: absolute;
  left: 2px;
  top: 4px;
  width: 13px;
  height: 13px;
  border-radius: 9999px;
  background-color: #40ff5e;
}

.robot.none {
  display: none;
}

.robot.at-a { transform: translateX(0px); }
.robot.at-b { transform: translateX(216px); }
.robot.at-c { transform: translateX(432px); }

.robot.mid-ab,
.robot.mid-ba { transform: translateX(108px); }
.robot.mid-bc,
.robot.mid-cb { transform: translateX(324px); }
.robot.mid-ac,
.robot.mid-ca { transform: translateX(216px); }

.robot.go-ab { animation: go-ab 11s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.go-ba { animation: go-ba 11s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.go-bc { animation: go-bc 13s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.go-cb { animation: go-cb 13s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.go-ac { animation: go-ac 24s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.go-ca { animation: go-ca 24s linear forwards, beat 1200ms ease-in-out infinite; }

.robot.re-ab { animation: re-ab 6s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.re-ba { animation: re-ba 6s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.re-bc { animation: re-bc 7s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.re-cb { animation: re-cb 7s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.re-ac { animation: re-ac 12s linear forwards, beat 1200ms ease-in-out infinite; }
.robot.re-ca { animation: re-ca 12s linear forwards, beat 1200ms ease-in-out infinite; }

@keyframes go-ab { from { transform: translateX(0px); } to { transform: translateX(199px); } }
@keyframes go-ba { from { transform: translateX(216px); } to { transform: translateX(17px); } }
@keyframes go-bc { from { transform: translateX(216px); } to { transform: translateX(415px); } }
@keyframes go-cb { from { transform: translateX(432px); } to { transform: translateX(233px); } }
@keyframes go-ac { from { transform: translateX(0px); } to { transform: translateX(397px); } }
@keyframes go-ca { from { transform: translateX(432px); } to { transform: translateX(35px); } }

@keyframes re-ab { from { transform: translateX(108px); } to { transform: translateX(199px); } }
@keyframes re-ba { from { transform: translateX(108px); } to { transform: translateX(17px); } }
@keyframes re-bc { from { transform: translateX(324px); } to { transform: translateX(415px); } }
@keyframes re-cb { from { transform: translateX(324px); } to { transform: translateX(233px); } }
@keyframes re-ac { from { transform: translateX(216px); } to { transform: translateX(397px); } }
@keyframes re-ca { from { transform: translateX(216px); } to { transform: translateX(35px); } }

@keyframes beat {
  from { opacity: 1; }
  50% { opacity: 0.55; }
  to { opacity: 1; }
}

.stations {
  display: flex;
  flex-direction: row;
  justify-content: space-between;
  margin-top: 2px;
}

.station {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 120px;
}

.station.A {
  align-items: flex-start;
}

.station.C {
  align-items: flex-end;
}

.station-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.station-name {
  color: rgba(64, 255, 94, 0.72);
  font-size: 18px;
  line-height: 22px;
}

.station.here .station-name,
.station.goal .station-name {
  color: #40ff5e;
  font-weight: 500;
}

.station-flag {
  color: #40ff5e;
  font-size: 13px;
  line-height: 16px;
}

.station-role {
  color: rgba(64, 255, 94, 0.48);
  font-size: 13px;
  line-height: 16px;
}

/* 주문 두 단계: 빈 원은 남은 단계, 밝게 채운 원은 지금, 덜 밝게 채운 원은 끝난 단계 */
.order {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
}

.order-label {
  margin-right: 4px;
}

.step {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.pip {
  width: 8px;
  height: 8px;
  border: 1px solid rgba(64, 255, 94, 0.48);
  border-radius: 9999px;
  box-sizing: border-box;
}

.pip.now {
  border-color: #40ff5e;
  background-color: #40ff5e;
}

.pip.done {
  border-color: rgba(64, 255, 94, 0.72);
  background-color: rgba(64, 255, 94, 0.72);
}

.step-text {
  color: rgba(64, 255, 94, 0.48);
  font-size: 15px;
  line-height: 20px;
}

.step.now .step-text {
  color: #40ff5e;
  font-weight: 500;
}

.step.done .step-text {
  color: rgba(64, 255, 94, 0.72);
}

.link {
  width: 36px;
  height: 1px;
  background-color: rgba(64, 255, 94, 0.24);
}

.link.done {
  background-color: rgba(64, 255, 94, 0.72);
}

.order-note {
  margin-left: 8px;
  color: rgba(64, 255, 94, 0.72);
  font-size: 13px;
  line-height: 16px;
}

/* 자막: 내가 한 말은 한 단계 어둡게, AI가 한 말은 가장 밝게 */
.log {
  display: flex;
  flex-direction: column;
  justify-content: center;
  height: 50px;
}

.say {
  display: flex;
  flex-direction: row;
  align-items: center;
  height: 24px;
}

.who {
  width: 36px;
  color: rgba(64, 255, 94, 0.48);
  font-size: 13px;
  line-height: 16px;
}

.said {
  width: 408px;
  font-size: 16px;
  line-height: 22px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.said.user {
  color: rgba(64, 255, 94, 0.72);
}

.said.agent {
  color: #40ff5e;
}

.hint {
  color: rgba(64, 255, 94, 0.48);
  font-size: 14px;
  line-height: 24px;
}
</style>
