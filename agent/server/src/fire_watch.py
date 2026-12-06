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


# The server words its fire sentence in Korean only. English and Chinese are built here from the fire fields.
ROBOTS = {
    "en": {"amr": "transport robot", "load_arm": "robot arm at station B", "unload_arm": "robot arm at station C"},
    "zh": {"amr": "运输机器人", "load_arm": "B站机械臂", "unload_arm": "C站机械臂"},
}
STARTED = {
    "en": "Fire alert. The {robot} is on fire. The fire robot is on its way.",
    "zh": "火警。{robot}起火，消防机器人已出动。",
}
# A new fire first waits for the wearer to approve the dispatch (phase "waiting"), so the alarm asks.
WAITING = {
    "en": "Fire alert. The {robot} is on fire. Shall I send the fire robot?",
    "zh": "火警。{robot}起火了。要派出消防机器人吗？",
}
PUT_OUT = {
    "en": "The fire on the {robot} is out. The fire robot is returning.",
    "zh": "{robot}的火已扑灭，消防机器人正在返回。",
}
UNKNOWN_ROBOT = {"en": "robot", "zh": "机器人"}


def announcements(before: Optional[dict], status: dict) -> Optional[dict]:
    """The fire sentence for each conversation language, keyed by language code, or None when nothing is to be said."""
    korean = announcement(before, status)
    if not korean:
        return None
    fire = status["fire"]
    wording = {"returning": PUT_OUT, "waiting": WAITING}.get(fire.get("phase"), STARTED)
    texts = {"ko": korean}
    for code, sentence in wording.items():
        texts[code] = sentence.format(robot=ROBOTS[code].get(fire.get("robot"), UNKNOWN_ROBOT[code]))
    return texts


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
            texts = announcements(fire, status)
            version, fire = status.get("version", ""), status.get("fire")
            if texts:
                await agent.say(texts)
            if not version:
                await asyncio.sleep(5)  # a server without versions would answer at once, forever
