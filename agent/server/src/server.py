# -*- coding: utf-8 -*-
"""
Agora Agent & Token Service — MCP Recipe

HTTP APIs:
- GET  /get_config     -> Generate connection config
- POST /startAgent     -> Start agent with MCP tool calling
- POST /stopAgent      -> Stop agent
"""
import asyncio
import json
import logging
import os
import random
import time
from typing import Any, Dict, Literal, Optional
from dotenv import load_dotenv

# Load environment variables from .env.local or .env
_base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_base_dir, '.env.local'), override=True)
load_dotenv(os.path.join(_base_dir, '.env'), override=True)

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from agora_agent.agentkit.token import generate_convo_ai_token
from agent import Agent

logger = logging.getLogger("uvicorn.error")

# --- MCP mount (single-process): serve the FastMCP server in this same uvicorn ---
from contextlib import asynccontextmanager
import mcp_server  # exposes `mcp = FastMCP(...)`
from voice import call_tool, local_only, parse_command
import fire_watch
import httpx
from urllib.parse import urlparse
from whip import create_whip_token, whip_url

# FastMCP serves the streamable-HTTP app at its default /mcp path; mounting the app
# at root lands the public endpoint at exactly /mcp (no trailing-slash redirect).
_mcp_asgi = mcp_server.mcp.streamable_http_app()


@asynccontextmanager
async def _lifespan(_app):
    # Starlette mount() does not auto-run a sub-app lifespan, so run the FastMCP
    # session manager here for the life of the server process.
    async with mcp_server.mcp.session_manager.run():
        # Speaks a fire alarm through running agents; idle while no conversation is on.
        watcher = asyncio.create_task(fire_watch.watch(agent)) if agent else None
        yield
        if watcher:
            watcher.cancel()


def _log_route_error(route: str, exc: Exception, **context) -> None:
    """Log route failures with safe request context and a traceback."""
    safe_context = {key: value for key, value in context.items() if value is not None}
    logger.exception(
        "Request failed route=%s context=%s error_type=%s error=%s",
        route,
        safe_context,
        type(exc).__name__,
        exc,
    )


def _to_http_error(exc: Exception) -> HTTPException:
    """Convert SDK exceptions to HTTP errors"""
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=500, detail=str(exc))
    return HTTPException(status_code=500, detail=f"Internal error: {exc}")

try:
    agent = Agent()
except ValueError as e:
    logger.exception(
        "Failed to initialize Agent. Check environment variables: %s", e,
    )
    agent = None


# FastAPI application
app = FastAPI(
    title="Agora MCP Recipe Service",
    version="1.0.0",
    description="Agora Conversational AI with MCP tool calling",
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter()


# Request models
class StartAgentRequest(BaseModel):
    """Request body for POST /startAgent"""
    channelName: str
    rtcUid: int
    userUid: int
    parameters: Optional[Dict[str, Any]] = None
    agentMode: Literal["pipeline", "realtime"] = "pipeline"
    stringUid: bool = False  # true when the user joined over WHIP
    language: Optional[Literal["ko", "en", "zh"]] = None  # conversation language; the backend default when absent


class VoiceRequest(BaseModel):
    """Request body for POST /voice"""
    text: str
    mock: bool = False  # true: this process's mock factory, false: MCP_ENDPOINT


class WhipOffer(BaseModel):
    """Request body for POST /whip_session"""
    sdp: str


class WhipClose(BaseModel):
    """Request body for POST /whip_close"""
    resource: str
    channel_name: str
    uid: int


class MockFireRequest(BaseModel):
    """Request body for POST /mock/fire"""
    robot: Optional[Literal["amr", "load_arm", "unload_arm"]] = None  # None puts the fire out
    phase: Literal["waiting", "dispatched", "spraying", "returning"] = "waiting"  # a new fire waits for approval


class StopAgentRequest(BaseModel):
    """Request body for POST /stopAgent"""
    agentId: str


# API endpoints
def _generate_channel_name() -> str:
    return f"mcp-{int(time.time())}-{random.randint(1000, 9999)}"


@router.get("/get_config")
async def get_config(
    channel: Optional[str] = Query(default=None),
    uid: Optional[int] = Query(default=None),
):
    """Generate connection configuration"""
    if agent is None:
        raise HTTPException(
            status_code=500,
            detail="Service not properly configured. Please check environment variables.",
        )

    try:
        user_uid = random.randint(1000, 9999999) if uid is None or uid <= 0 else uid
        agent_uid = str(random.randint(10000000, 99999999))
        channel_name = channel or _generate_channel_name()

        app_id = os.getenv("AGORA_APP_ID")
        app_certificate = os.getenv("AGORA_APP_CERTIFICATE")

        token = generate_convo_ai_token(
            app_id=app_id,
            app_certificate=app_certificate,
            channel_name=channel_name,
            uid=user_uid,
            token_expire=3600,
        )

        config_data = {
            "app_id": app_id,
            "token": token,
            "uid": str(user_uid),
            "channel_name": channel_name,
            "agent_uid": agent_uid,
        }

        return {
            "code": 0,
            "data": config_data,
            "msg": "success",
        }
    except Exception as e:
        _log_route_error("/get_config", e, channel=channel, uid=uid)
        raise _to_http_error(e)


@router.post("/startAgent")
async def start_agent(request: StartAgentRequest):
    """Start agent with MCP tool calling in a channel"""
    if agent is None:
        raise HTTPException(
            status_code=500,
            detail="Service not properly configured. Please check environment variables.",
        )

    try:
        output_audio_codec = None
        if request.parameters:
            output_audio_codec = request.parameters.get("output_audio_codec")

        result = await agent.start(
            channel_name=request.channelName,
            agent_uid=request.rtcUid,
            user_uid=request.userUid,
            output_audio_codec=output_audio_codec,
            agent_mode=request.agentMode,
            string_uid=request.stringUid,
            language=request.language,
        )
        return {"code": 0, "msg": "success", "data": result}
    except Exception as e:
        _log_route_error(
            "/startAgent",
            e,
            channelName=request.channelName,
            rtcUid=request.rtcUid,
            userUid=request.userUid,
        )
        raise _to_http_error(e)


@router.get("/status")
async def factory_status(since: Optional[str] = None):
    """Mock factory state for the glasses HUD; the Ubuntu server serves the real one."""
    status = mcp_server._status()
    if since == status["version"]:
        # shortcut: re-checks once after 1.5 s instead of holding the request until a change
        # (the Ubuntu server holds up to 25 s); upgrade if this mock ever sits behind a metered tunnel.
        await asyncio.sleep(1.5)
        status = mcp_server._status()
    return status


WHIP_BASE_URL = os.getenv("AGORA_WHIP_BASE_URL", "https://ap-webrtc-whip.ap.sd-rtn.com")


@router.get("/whip", dependencies=[Depends(local_only)])
async def whip_page():
    """Desktop stand-in for the glasses: talks to the agent over plain WebRTC (WHIP)."""
    return FileResponse(os.path.join(os.path.dirname(__file__), "whip.html"))


@router.post("/whip_credentials", dependencies=[Depends(local_only)])
async def whip_credentials():
    """Short-lived WHIP credentials for the glasses app (agora-aiui-sdk direct mode).

    The app connects its audio with these, then calls POST /startAgent with the same
    channel_name, uid and agent_uid plus stringUid: true, so the agent joins that channel.
    The token only opens this one channel and expires in ten minutes.
    """
    user_uid = random.randint(1000, 9999999)
    channel_name = _generate_channel_name()
    return {
        "base_url": WHIP_BASE_URL,
        "channel_name": channel_name,
        "uid": str(user_uid),
        "agent_uid": random.randint(10000000, 99999999),
        "token": create_whip_token(os.getenv("AGORA_APP_ID"), os.getenv("AGORA_APP_CERTIFICATE"), channel_name),
    }


@router.post("/whip_session", dependencies=[Depends(local_only)])
async def whip_session(body: WhipOffer):
    """Open a duplex WHIP session in a fresh channel and return the gateway's SDP answer.

    The offer is relayed here so the WHIP token never reaches the page. Start the agent
    afterwards with POST /startAgent using the returned channel_name, agent_uid and uid.
    """
    user_uid = random.randint(1000, 9999999)
    agent_uid = random.randint(10000000, 99999999)
    channel_name = _generate_channel_name()
    token = create_whip_token(os.getenv("AGORA_APP_ID"), os.getenv("AGORA_APP_CERTIFICATE"), channel_name)
    async with httpx.AsyncClient(timeout=15) as http:
        answer = await http.post(
            whip_url(WHIP_BASE_URL, channel_name, str(user_uid)),
            content=body.sdp,
            headers={"Content-Type": "application/sdp", "Authorization": f"Bearer {token}"},
        )
    if answer.status_code // 100 != 2:
        logger.warning("WHIP gateway refused the offer: %s %s", answer.status_code, answer.text[:200])
        raise HTTPException(status_code=502, detail=f"WHIP gateway answered {answer.status_code}")
    location = answer.headers.get("location")
    logger.info("WHIP session opened channel=%s uid=%s resource=%s", channel_name, user_uid, location)
    return {
        "answer": answer.text,
        "channel_name": channel_name,
        "uid": user_uid,
        "agent_uid": agent_uid,
        "resource": str(answer.url.join(location)) if location else None,
    }


@router.post("/whip_close", dependencies=[Depends(local_only)])
async def whip_close(body: WhipClose):
    """Release the WHIP session at the gateway."""
    # The gateway hands the session to an edge node, so the resource is on another *.sd-rtn.com host.
    target = urlparse(body.resource)
    if target.scheme != "https" or not (target.hostname or "").endswith(".sd-rtn.com"):
        raise HTTPException(status_code=400, detail="Not a resource of the Agora WHIP gateway.")
    token = create_whip_token(os.getenv("AGORA_APP_ID"), os.getenv("AGORA_APP_CERTIFICATE"), body.channel_name)
    async with httpx.AsyncClient(timeout=10) as http:
        gone = await http.delete(body.resource, headers={"Authorization": f"Bearer {token}"})
    return {"status": gone.status_code}


@router.post("/whip_log", dependencies=[Depends(local_only)])
async def whip_log(report: Dict[str, Any]):
    """The test page reports what it measured, so an unattended run leaves a record."""
    logger.info("whip test: %s", json.dumps(report, ensure_ascii=False))
    return {"ok": True}


@router.post("/mock/fire", dependencies=[Depends(local_only)])
async def mock_fire(body: MockFireRequest):
    """Start, advance or clear a fire on the mock factory (the real one has a button in Isaac Sim)."""
    return mcp_server.set_fire(body.robot, body.phase)


@router.get("/talk", dependencies=[Depends(local_only)])
async def talk_page():
    """Push-to-talk page for the direct voice path (no Agora, no LLM)."""
    return FileResponse(os.path.join(os.path.dirname(__file__), "talk.html"))


@router.post("/voice", dependencies=[Depends(local_only)])
async def voice(body: VoiceRequest, request: Request):
    """Map one spoken sentence to one factory tool call and return the sentence to say back."""
    tool, arguments = parse_command(body.text)
    if tool is None:
        return {"tool": None, "say": arguments}
    if body.mock:
        endpoint, token = f"{request.base_url}mcp", None
    else:
        endpoint, token = os.getenv("MCP_ENDPOINT"), os.getenv("MCP_TOKEN")
    try:
        say = await call_tool(endpoint, token, tool, arguments)
    except Exception as e:
        _log_route_error("/voice", e, tool=tool, mock=body.mock)
        return {"tool": tool, "args": arguments, "say": "로봇 서버에 연결하지 못했습니다.", "error": True}
    return {"tool": tool, "args": arguments, "say": say}


@router.post("/stopAgent")
async def stop_agent(request: StopAgentRequest):
    """Stop agent by ID"""
    if agent is None:
        raise HTTPException(
            status_code=500,
            detail="Service not properly configured. Please check environment variables.",
        )

    try:
        await agent.stop(request.agentId)
        return {"code": 0, "msg": "success"}
    except Exception as e:
        _log_route_error("/stopAgent", e, agentId=request.agentId)
        raise _to_http_error(e)


app.include_router(router)

# Mount the FastMCP streamable-HTTP server in-process (serves its own /mcp path).
# Agora cloud reaches it at <public-url>/mcp — same process, same port as the
# token endpoints. Mounted last, so the server's own routes match first.
app.mount("/", _mcp_asgi)


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    # Loopback by default: /startAgent spends Agora minutes and must not be open to the whole Wi-Fi.
    # The web app, the simulator and a tunnel all connect from this machine. Set HOST=0.0.0.0 to deploy.
    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=port)
