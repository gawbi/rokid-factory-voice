#!/usr/bin/env bash
# MCP 도구를 터미널에서 호출한다.
#   ./call.sh get_factory_status
#   ./call.sh move_robot '{"station":"B"}'
#   URL=https://<공개 주소>/mcp ./call.sh stop_all      # 공개 URL로
set -euo pipefail
cd "$(dirname "$0")"
set -a; . ./.env; set +a
curl -sS -w '\n[HTTP %{http_code}, %{time_total}초]\n' -X POST "${URL:-http://127.0.0.1:8000/mcp}" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -H "Authorization: Bearer $MCP_TOKEN" \
  -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"$1\",\"arguments\":${2:-{\}}}}"
