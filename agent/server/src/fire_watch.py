"""Say a fire alarm through the running agents the moment the factory reports one.

Without this the agent only mentions a fire when the worker asks for the status.
The Ubuntu server holds GET /status?since=<version> until the state changes, so
this costs one request per change (plus one per 25 s while a conversation is on).
"""
import asyncio
import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger("uvicorn.error")


def status_url() -> str:
    """GET /status lives next to /mcp on the factory server."""
    return os.getenv("FACTORY_STATUS_URL") or os.getenv("MCP_ENDPOINT", "").rsplit("/mcp", 1)[0] + "/status"


def announcement(before: Optional[dict], status: dict) -> Optional[str]:
    """Sentence to speak when a fire starts or has just been put out, else None."""
    fire = status.get("fire")
    if not fire:
        return None
    started = before is None
    put_out = fire.get("phase") == "returning" and not started and before.get("phase") != "returning"
    if not (started or put_out):
        return None
    # The server puts the fire sentence first in its summary; reuse its wording.
    first = (status.get("summary") or "").split(". ")[0].rstrip(".")
    return f"{first}." if first else f"{fire.get('name', '로봇')}에 화재가 발생했습니다."


async def watch(agent) -> None:
    token = os.getenv("MCP_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    version, fire = "", None
    async with httpx.AsyncClient(timeout=35) as http:
        while True:
            if not agent.has_sessions():
                # Nobody to tell, so do not spend tunnel requests.
                version = ""
                await asyncio.sleep(2)
                continue
            try:
                response = await http.get(status_url(), params={"since": version}, headers=headers)
                response.raise_for_status()
                status = response.json()
            except Exception as e:
                logger.warning("fire watch: cannot read %s (%s)", status_url(), type(e).__name__)
                await asyncio.sleep(5)
                continue
            text = announcement(fire, status)
            version, fire = status.get("version", ""), status.get("fire")
            if text:
                await agent.say(text)
            if not version:
                await asyncio.sleep(5)  # a server without versions would answer at once, forever
