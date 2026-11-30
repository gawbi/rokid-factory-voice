#!/usr/bin/env bash
# Isaac Sim, ngrok 터널, MCP 서버를 한 번에 켠다. Ctrl-C 한 번(또는 Isaac Sim 창 닫기)으로 전부 끈다.
#   ./run.sh               공개 URL까지
#   NO_TUNNEL=1 ./run.sh   터널 없이 이 노트북 안에서만
#   ./run.sh --eye 3.2 -3.6 2.8 --target 6.9 0.3 0.7   카메라를 B 스테이션 가까이로
set -eo pipefail
cd "$(dirname "$0")"
mkdir -p logs
set -a; . ./.env; set +a
source /opt/ros/jazzy/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST # 같은 네트워크의 다른 ROS 2와 섞이지 않게 이 노트북 안으로 제한

# balanced 프로파일은 부하 중에도 CPU 클럭을 묶어 15fps가 된다(실측). 켜 둔 동안만 performance로 올린다.
PROFILE=$(powerprofilesctl get 2>/dev/null || true)
[ -n "$PROFILE" ] && powerprofilesctl set performance

PIDS=()
cleanup() {
  local code=$?
  trap - EXIT INT TERM
  echo; echo "끄는 중..."
  kill "${PIDS[@]}" 2>/dev/null || true
  for _ in $(seq 10); do kill -0 "${PIDS[@]}" 2>/dev/null || break; sleep 0.5; done
  kill -9 "${PIDS[@]}" 2>/dev/null || true # Kit은 SIGTERM에 내려가지 않을 때가 있다
  [ -n "$PROFILE" ] && powerprofilesctl set "$PROFILE"
  exit "$code"
}
trap cleanup EXIT INT TERM

wait_for() { # wait_for <이름> <pid> <준비됐는지 확인하는 명령...>
  local name=$1 pid=$2
  shift 2
  until "$@" >/dev/null 2>&1; do
    kill -0 "$pid" 2>/dev/null || { echo "$name 이(가) 뜨지 못했습니다. logs/ 의 로그를 확인하세요."; exit 1; }
    sleep 1
  done
}

if [ -z "${NO_TUNNEL:-}" ]; then
  # 터널을 먼저 연다. 주소를 못 잡으면(다른 기기가 사용 중) Isaac Sim을 띄우기 전에 바로 실패한다.
  echo "[1/3] ngrok 터널"
  ngrok http 8000 --log stdout >logs/ngrok.log 2>&1 &
  PIDS+=($!)
  tunnel_url() { curl -s http://127.0.0.1:4040/api/tunnels | python3 -c 'import sys, json; print(json.load(sys.stdin)["tunnels"][0]["public_url"])'; }
  wait_for "ngrok" $! tunnel_url
  PUBLIC_URL=$(tunnel_url)
  export PUBLIC_HOST=${PUBLIC_URL#https://} # 서버가 이 Host를 허용 목록에 넣는다(없으면 421)
fi

echo "[2/3] Isaac Sim (에셋을 내려받느라 30초쯤 걸립니다)"
: >logs/sim.log
~/isaacsim62_env/bin/python sim.py "$@" >logs/sim.log 2>&1 & # run.sh에 준 인자는 sim.py로 넘어간다(카메라 등)
PIDS+=($!)
wait_for "Isaac Sim" $! grep -q '\[SIM\] READY' logs/sim.log

echo "[3/3] MCP 서버"
.venv/bin/python server.py >logs/server.log 2>&1 &
PIDS+=($!)
# HTTP가 뜬 것만으로는 부족하다. 서버가 Isaac Sim의 /odom을 받기 시작해야 첫 호출이 "연결 끊김"으로 답하지 않는다.
linked() { local out; out=$(./call.sh get_factory_status 2>/dev/null) && [[ $out != *끊겨* ]]; }
wait_for "MCP 서버" $! linked

echo
echo "준비 완료."
echo "  로컬 주소: http://127.0.0.1:8000/mcp"
[ -n "${PUBLIC_URL:-}" ] && echo "  공개 주소: $PUBLIC_URL/mcp   <- 맥북의 Agora 설정 endpoint"
echo "  토큰:      .env 의 MCP_TOKEN (Authorization: Bearer <토큰>)"
echo "  시험:      ./call.sh move_robot '{\"station\":\"B\"}'"
echo "Ctrl-C 로 전부 끕니다."
wait -n || true
echo "프로세스 하나가 끝나서 나머지도 끕니다."
