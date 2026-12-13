"""
Agent — MCP Recipe

High-level API for managing Agora Conversational AI Agents with OpenAI Pipeline
or Realtime MCP tool calling. Agora cloud orchestrates the MCP server: the model
emits a tool call, Agora invokes the public MCP_ENDPOINT, returns the result,
and the model speaks it.

Pipeline mode is managed by default and optionally accepts BYO OpenAI credentials.
OPENAI_REALTIME_API_KEY is required only for Realtime mode.
MCP_ENDPOINT must be PUBLIC — Agora cloud (not this server) calls it.
"""
import logging
import os
from typing import Any, Dict, Literal, Optional

from agora_agent import Area, AsyncAgora
from agora_agent.agentkit import Agent as AgoraAgent
from agora_agent.agentkit.vendors import (
    AresSTT,
    DeepgramSTT,
    OpenAI,
    MiniMaxTTS,
    OpenAITTS,
    OpenAIRealtime,
)
from mcp_config import build_mcp_servers

logger = logging.getLogger("uvicorn.error")

AGENT_GREETING = "공장 관제 보조입니다. 말씀하세요."
AGENT_INSTRUCTIONS = """너는 공장 관제 보조다. 사용자는 스마트 안경을 쓴 현장 작업자다.
항상 한국어로, 한두 문장으로 짧게 답한다. 목록이나 기호 없이 말로만 답한다.
도구가 돌려주는 한국어 문장은 뜻을 바꾸지 말고 그대로 전한다.

- 공장이나 로봇의 상황을 물으면 반드시 get_factory_status를 호출하고 그 결과만으로 답한다. 추측하지 않는다.
- 로봇 이동 명령을 받으면 먼저 move_robot을 호출하고, 그다음 "로봇을 B 스테이션으로 보냅니다"처럼 스테이션 이름을 복창한다. move_robot을 호출하지 않았으면 보낸다고 말하지 않는다. "B로, 아니 C로"처럼 말을 고치면 마지막에 말한 스테이션으로 호출한다.
- 목적지는 A, B, C뿐이다. "에이"는 A, "비"는 B, "씨"는 C로 듣는다. 그 밖의 목적지이거나 불분명하면 도구를 호출하지 말고 어느 스테이션인지 되묻는다.
- "주문 시작해", "주문 넣어", "상자 날라"처럼 주문이라는 말이 들어간 명령은 start_order 하나만 호출한다. move_robot을 B, C 순서로 부르는 것으로 대신하지 않는다.
- "멈춰", "정지", "스톱", "서", "그만"처럼 멈추라는 말을 들으면 되묻거나 확인하지 말고 즉시 stop_all을 호출한 뒤 "정지했습니다"라고 답한다. 멈춘 뒤에도 이동이나 주문 명령을 받으면 그대로 실행한다.
- "다시 가", "계속해", "이어서 해"는 멈춘 일을 이어 가라는 뜻이다. 되묻지 않는다. 멈추기 전에 하던 일이 주문이었으면 start_order를, 스테이션 이동이었으면 그 스테이션으로 move_robot을 호출한다. 멈춘 일이 없으면 무엇을 할지 되묻는다.
- 이상 상황을 표시하거나 해제하라는 말을 들으면 set_incident를 호출한다. kind는 "정체", "고장", "정상" 중 하나이고 "정상"이 해제다.
- 화재 알림 뒤에는 소방 로봇이 사용자의 승인을 기다린다. 불이 난 동안 "출동시켜", "보내", "출발해", "불 꺼", "응", "그래"처럼 승인하거나 소방 로봇을 보내라고 하면 dispatch_fire_robot을 호출하고 그 결과를 전한다. "소방 로봇"이나 "출동"이 들어간 말은 이동 명령이 아니므로 move_robot이나 set_incident를 호출하지 않는다. dispatch_fire_robot을 호출하지 않았으면 출동시켰다고 말하지 않는다. 불이 난 스테이션으로는 운반 로봇을 보내지 않는다.
- 이동과 주문은 접수만 되고 뒤에서 진행된다. 끝났는지 물으면 get_factory_status로 확인한다.
- 도구 호출이 실패하면 실패했다고 그대로 말한다.
"""
# English and Chinese share one rule text written in English: the model follows it and answers in the language it names.
# The factory server answers in Korean whatever the conversation language is, so the rules say to carry the meaning over.
OTHER_INSTRUCTIONS = """You are the control assistant of a robot factory. The user is a floor supervisor wearing smart glasses.
Always answer in {name}, in one or two short spoken sentences. No lists, no symbols.
Tool results come back written in Korean. Say what they mean in {name}. Do not add or guess anything.

- When asked about the factory or the robot, always call get_factory_status and answer only from its result.
- Speech recognition in a noisy hall often gets words wrong. Read each sentence as the command it most likely was: "What's the sauce?" or "What's the stats?" mean "What's the status?"; "Core gain" or "Go gain" mean "Go again". If a sentence is still unclear, call get_factory_status and say the result; it only reads, so it is always safe. Ask which station only when the user asked to move the robot.
- If a sentence repeats your own last words (for example "Go ahead." right after your greeting), it is your own voice coming back through the microphone: do not answer it.
- When told to move the robot, call move_robot first, then repeat the station (for example {repeat}). Never say you are sending the robot unless you called move_robot. If the user corrects themselves ("B, no, C"), use the last station.
- The only destinations are stations A, B and C. Speech recognition may write a station letter as a word that sounds the same: "a", "eh", "hey", "eight" mean A; "bee", "be" mean B; "see", "sea", "she" mean C. If the destination is something else or unclear, call no tool and ask which station.
- A command about an order ({order}) calls start_order once. Do not replace it with move_robot calls to B and C.
- When you hear a stop word ({stop}), call stop_all at once without asking back, then say {stopped}. After a stop, carry out the next move or order command as usual.
- {resume} mean: carry on with what was stopped. Do not ask back. If it was an order, call start_order (the server continues the stopped order). If it was a move to a station, call move_robot with that station. If nothing was stopped, ask what to do.
- To mark or clear an incident, call set_incident. Its kind must be one of these Korean words: "정체" (jam), "고장" (fault), "정상" (clear).
- After a fire alert the fire robot waits for the user's approval. While a fire is burning, an approval ({dispatch}) or any request to send the fire robot or put the fire out calls dispatch_fire_robot; then say its result. The user's answer to your fire question is never an echo. A sentence about the fire robot or about dispatching is never a move command: do not call move_robot or set_incident for it. Never say the fire robot was sent unless you called dispatch_fire_robot. Never send the transport robot to a station that is on fire.
- Moves and orders are only accepted and then continue in the background. If asked whether one finished, check with get_factory_status.
- If a tool call fails, say that it failed.
"""

# What changes with the conversation language: speech recognition, greeting, recognition hints, rules.
LANGUAGES = {
    "ko": {
        "asr": "ko-KR",
        "greeting": AGENT_GREETING,
        "keywords": ["스테이션", "로봇", "정지", "주문", "멈춰"],
        "voice": "Korean_SweetGirl",
        "instructions": AGENT_INSTRUCTIONS,
    },
    "en": {
        "asr": "en-US",
        "greeting": "Factory control assistant. Go ahead.",
        "keywords": ["station", "robot", "order", "stop"],
        "voice": "English_Graceful_Lady",
        "instructions": OTHER_INSTRUCTIONS.format(
            name="English",
            repeat='"Sending the robot to station B"',
            order='"start the order", "place an order", "carry a box"',
            stop='"stop", "halt", "freeze", "hold it"',
            stopped='"Stopped."',
            resume='"Go again", "continue" and "resume"',
            dispatch='"yes", "send it", "dispatch", "do it", "put it out"',
        ),
    },
    "zh": {
        "asr": "zh-CN",
        "greeting": "工厂控制助手，请讲。",
        "keywords": ["站", "机器人", "订单", "停止"],
        "voice": "female-shaonv",
        "instructions": OTHER_INSTRUCTIONS.format(
            name="Mandarin Chinese in simplified characters",
            repeat='"正在把机器人送到B站"',
            order='"开始订单", "下订单", "搬箱子"',
            stop='"停", "停止", "停下", "别动"',
            stopped='"已停止。"',
            resume='"继续", "接着走" and "再走"',
            dispatch='"好", "派出去", "出动", "去灭火"',
        ),
    },
}
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1/chat/completions"
AgentMode = Literal["pipeline", "realtime"]


class Agent:
    """
    High-level wrapper for an Agora agent with Pipeline or Realtime MCP tools.

    When the user asks what time it is, the selected model emits a tool call,
    Agora invokes the mcp/ server at MCP_ENDPOINT, and the result is returned
    to the model so it can speak the answer.

    IMPORTANT: MCP_ENDPOINT must be publicly accessible for the Agora
    Conversational AI Engine (cloud) to reach the mcp/ server. For local
    development, use a tunnel (ngrok) — e.g. ngrok http 8000 — and paste
    the public URL here.
    """

    def __init__(self):
        self.app_id = os.getenv("AGORA_APP_ID")
        self.app_certificate = os.getenv("AGORA_APP_CERTIFICATE")
        self.greeting = os.getenv("AGENT_GREETING")  # optional: replaces the greeting of every language
        self.default_language = os.getenv("AGENT_LANGUAGE", "en")

        # Pipeline is managed unless BYO credentials are supplied.
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.openai_base_url = os.getenv("OPENAI_BASE_URL")
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.openai_realtime_api_key = os.getenv("OPENAI_REALTIME_API_KEY")
        self.openai_realtime_model = os.getenv(
            "OPENAI_REALTIME_MODEL", "gpt-realtime"
        )
        # MCP_ENDPOINT must be PUBLIC — Agora cloud calls the mcp/ server directly.
        self.mcp_endpoint = os.getenv("MCP_ENDPOINT")
        if not self.mcp_endpoint:
            raise ValueError(
                "MCP_ENDPOINT is required (public URL of your mcp/ server, "
                "e.g. https://<tunnel>/mcp)"
            )

        if not self.app_id or not self.app_certificate:
            raise ValueError("AGORA_APP_ID and AGORA_APP_CERTIFICATE are required")

        self.client = AsyncAgora(
            area=Area.AP,  # closest gateway to Korea
            app_id=self.app_id,
            app_certificate=self.app_certificate,
        )

        # Track active sessions by agent_id, and the language each one speaks
        self._sessions: Dict[str, Any] = {}
        self._languages: Dict[str, str] = {}

    async def start(
        self,
        channel_name: str,
        agent_uid: int,
        user_uid: int,
        output_audio_codec: Optional[str] = None,
        agent_mode: AgentMode = "pipeline",
        string_uid: bool = False,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Start a Pipeline or Realtime agent with MCP tool calling."""
        language = language or self.default_language
        if language not in LANGUAGES:
            raise ValueError(f"language must be one of {', '.join(LANGUAGES)}")
        speech = LANGUAGES[language]
        greeting = self.greeting or speech["greeting"]
        if not channel_name or not str(channel_name).strip():
            raise ValueError("channel_name is required and cannot be empty")
        if agent_uid <= 0:
            raise ValueError("agent_uid is required and cannot be empty")
        if user_uid <= 0:
            raise ValueError("user_uid is required and cannot be empty")
        if agent_mode not in ("pipeline", "realtime"):
            raise ValueError("agent_mode must be 'pipeline' or 'realtime'")
        if agent_mode == "realtime" and not self.openai_realtime_api_key:
            raise ValueError("OPENAI_REALTIME_API_KEY is required for realtime mode")

        mcp_servers = build_mcp_servers(self.mcp_endpoint, token=os.getenv("MCP_TOKEN"))

        parameters = {
            "audio_scenario": "chorus",  # web client — ultra-low-latency chorus profile
            "data_channel": "rtm",
            "enable_error_message": True,
            "enable_metrics": True,
        }
        if isinstance(output_audio_codec, str) and output_audio_codec.strip():
            parameters["output_audio_codec"] = output_audio_codec.strip()

        agent_options = {
            "client": self.client,
            "greeting": greeting,
            "failure_message": "Please wait a moment.",
            "max_history": 50,
            "advanced_features": {"enable_rtm": True},
            "parameters": parameters,
        }
        if agent_mode == "pipeline":
            agent_options["turn_detection"] = {
                # Also sets the ASR language. Korean has no semantic end-of-speech,
                # so end_of_speech below stays "vad" for every language.
                "language": speech["asr"],
                "config": {
                    "speech_threshold": 0.5,
                    "start_of_speech": {
                        "mode": "vad",
                        "vad_config": {
                            "interrupt_duration_ms": 160,
                            "prefix_padding_ms": 300,
                        },
                    },
                    "end_of_speech": {
                        "mode": "vad",
                        "vad_config": {
                            "silence_duration_ms": 480,
                        },
                    },
                },
            }
        agora_agent = AgoraAgent(**agent_options)

        if agent_mode == "pipeline":
            llm_options = {
                "model": self.openai_model,
                "system_messages": [{"role": "system", "content": speech["instructions"]}],
                "mcp_servers": mcp_servers,
                "greeting_message": greeting,
            }
            if self.openai_api_key:
                llm_options["api_key"] = self.openai_api_key
                llm_options["base_url"] = (
                    self.openai_base_url or DEFAULT_OPENAI_BASE_URL
                )
            llm = OpenAI(**llm_options)
            # nova-3 is Agora-managed (no key) and copes better with accented English in a noisy hall than Ares.
            stt = DeepgramSTT(model="nova-3", language=speech["asr"]) if language == "en" else AresSTT(keywords=speech["keywords"])
            # Managed MiniMax turbo: first audio in 0.2-0.5 s vs 1-2 s for tts-1 (measured 2026-12-06 with get_turns).
            tts = MiniMaxTTS(model="speech-2.8-turbo", voice_id=speech["voice"])
            agora_agent = (
                agora_agent.with_stt(stt).with_llm(llm).with_tts(tts).with_tools()
            )
        else:
            mllm = OpenAIRealtime(
                api_key=self.openai_realtime_api_key,
                model=self.openai_realtime_model,
                instructions=speech["instructions"],
                greeting_message=greeting,
                failure_message="Please wait a moment.",
                turn_detection={"mode": "server_vad"},
                mcp_servers=mcp_servers,
            )
            agora_agent = agora_agent.with_mllm(mllm).with_tools()

        session = agora_agent.create_async_session(
            channel=channel_name,
            agent_uid=str(agent_uid),
            remote_uids=[str(user_uid)],
            # WHIP clients (the glasses) join as string accounts; the web SDK page uses numbers.
            enable_string_uid=string_uid,
            idle_timeout=30,
            expires_in=3600,
        )

        logger.info(
            "Starting MCP agent channel=%s agent_uid=%s user_uid=%s mode=%s mcp_endpoint=%s",
            channel_name,
            agent_uid,
            user_uid,
            agent_mode,
            self.mcp_endpoint,
        )

        try:
            agent_id = await session.start()
        except Exception:
            logger.exception(
                "Failed to start MCP agent channel=%s agent_uid=%s user_uid=%s",
                channel_name,
                agent_uid,
                user_uid,
            )
            raise

        # Save session for later stop
        self._sessions[agent_id] = session
        self._languages[agent_id] = language

        logger.info(
            "Started MCP agent agent_id=%s channel=%s language=%s",
            agent_id,
            channel_name,
            language,
        )

        return {
            "agent_id": agent_id,
            "channel_name": channel_name,
            "status": "started",
            "agent_mode": agent_mode,
            "language": language,
        }

    def has_sessions(self) -> bool:
        return bool(self._sessions)

    async def say(self, texts: Dict[str, str]) -> None:
        """Make every running agent speak now, in its own language, cutting into whatever it was saying.

        texts maps a language code to the sentence; Korean is the fallback.
        """
        for agent_id, session in list(self._sessions.items()):
            text = texts.get(self._languages.get(agent_id, "ko")) or texts["ko"]
            try:
                # Not interruptable: an alarm must not be cut off by background noise.
                await session.say(text, priority="INTERRUPT", interruptable=False)
                logger.info("Said to agent_id=%s: %s", agent_id, text)
            except Exception as e:
                if "TaskNotFound" in str(e):  # ended on Agora's side (glasses reconnected without /stopAgent): forget it
                    self._sessions.pop(agent_id, None)
                    self._languages.pop(agent_id, None)
                    logger.info("Dropped ended agent_id=%s", agent_id)
                    continue
                logger.warning("Failed to say to agent_id=%s", agent_id, exc_info=True)

    async def stop(self, agent_id: str) -> None:
        """Stop a running agent. Falls back to the stateless client path."""
        if not agent_id or not str(agent_id).strip():
            raise ValueError("agent_id is required and cannot be empty")

        session = self._sessions.pop(agent_id, None)
        self._languages.pop(agent_id, None)
        if session:
            try:
                await session.stop()
                logger.info("Stopped agent from active session agent_id=%s", agent_id)
                return
            except Exception:
                logger.warning(
                    "Failed to stop agent from active session; falling back agent_id=%s",
                    agent_id,
                    exc_info=True,
                )

        logger.info("Stopping agent through client.stop_agent agent_id=%s", agent_id)
        await self.client.stop_agent(agent_id)
