"""Direct voice commands: a fixed phrase maps to one factory tool call.

No LLM and no Agora in this path, so it costs nothing per minute. The browser
turns speech into text (talk.html); this module decides which tool that text
means and calls the factory MCP server itself.
"""
import json
import re
from typing import Optional, Tuple

from fastapi import HTTPException, Request
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

STOP_WORDS = ("멈춰", "멈추", "멈춤", "정지", "스톱", "그만")
INCIDENT_KINDS = ("정체", "고장", "정상")
MOVE_WORDS = ("보내", "이동", "출발")
STATUS_WORDS = ("상황", "상태", "현황", "어때", "어디")
LETTERS = {"A": "A", "B": "B", "C": "C", "에이": "A", "비": "B", "씨": "C"}

# A station name must stand alone: the "비" in "준비" or the "씨" in "날씨" is not a station.
_STATION = re.compile(r"(?<![가-힣A-Za-z])(A|B|C|에이|비|씨)(?![A-Za-z])\s*(스테이션|구역)?\s*(으로|로)?", re.I)

ASK_STATION = "A, B, C 중 어느 스테이션인가요?"
NOT_UNDERSTOOD = "알아듣지 못했습니다. 상황, 이동, 주문, 멈춰 중에서 말해 주세요."


def local_only(request: Request) -> None:
    """Refuse callers that are not on this machine.

    The routes guarded by this act on the factory with our own token, so a
    caller elsewhere on the Wi-Fi must not reach them. A tunnel (ngrok) also
    connects from loopback, but it marks what it forwards with X-Forwarded-For.
    """
    host = request.client.host if request.client else ""
    if host not in ("127.0.0.1", "::1") or "x-forwarded-for" in request.headers:
        raise HTTPException(status_code=403, detail="This route only answers requests from this machine.")


def parse_command(text: str) -> Tuple[Optional[str], object]:
    """Return (tool, arguments), or (None, sentence to say back) when no tool should run."""
    # Stop is checked first so that it wins over anything else in the sentence.
    if any(w in text for w in STOP_WORDS):
        return "stop_all", {}

    found = _STATION.search(text)
    station = LETTERS[found.group(1).upper()] if found else None
    kind = next((k for k in INCIDENT_KINDS if k in text), None)

    if kind and station:
        return "set_incident", {"station": station, "kind": kind}
    if "주문" in text:
        return "start_order", {}
    if any(w in text for w in MOVE_WORDS) or (found and found.group(3)):
        if station:
            return "move_robot", {"station": station}
        return None, ASK_STATION
    if any(w in text for w in STATUS_WORDS):
        return "get_factory_status", {}
    return None, NOT_UNDERSTOOD


async def call_tool(endpoint: str, token: Optional[str], tool: str, arguments: dict) -> str:
    """Call one tool on the factory MCP server and return the sentence to speak."""
    headers = {"Authorization": f"Bearer {token}"} if token else None
    async with streamablehttp_client(endpoint, headers=headers, timeout=10) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments)
    text = " ".join(c.text for c in result.content if getattr(c, "text", None))
    if result.isError:
        raise RuntimeError(text)
    try:
        return json.loads(text)["summary"]  # the local mock returns its status object
    except (ValueError, KeyError, TypeError):
        return text  # the Ubuntu server returns a ready-to-read Korean sentence
