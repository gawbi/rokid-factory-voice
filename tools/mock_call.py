"""Call a tool on the local mock factory server: python3 tools/mock_call.py <tool> ['<json args>']"""
import json
import sys
import urllib.request

URL = "http://localhost:8000/mcp"
HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


def post(body, session_id=None):
    headers = {**HEADERS, **({"mcp-session-id": session_id} if session_id else {})}
    reply = urllib.request.urlopen(urllib.request.Request(URL, data=json.dumps(body).encode(), headers=headers), timeout=10)
    return reply.headers.get("mcp-session-id"), reply.read().decode()


def call(tool, arguments=None):
    """The mock keeps MCP sessions, so each call does the handshake first."""
    session_id, _ = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "mock-call", "version": "0"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session_id)
    _, out = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                   "params": {"name": tool, "arguments": arguments or {}}}, session_id)
    return out


if __name__ == "__main__":
    print(call(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})[-200:].strip())
