"""WHIP access to an Agora channel for clients that cannot run the Agora Web SDK.

Rokid glasses join through Agora's duplex WHIP gateway (plain WebRTC: microphone up,
agent voice down). The gateway takes its own short JWT, signed with the App Certificate;
it is not an RTC AccessToken. Token and URL shapes follow the reference backend in
yodaos-project/agora-aiui-sdk (examples/server/token.js, src/agora.js).
"""
import base64
import hashlib
import hmac
import json
import time
from urllib.parse import quote


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def create_whip_token(app_id: str, certificate: str, channel: str, lifetime: int = 600) -> str:
    """The identity is not in the token: it travels in the URL's stringuid parameter."""
    def part(value: dict) -> str:
        return _b64url(json.dumps(value, separators=(",", ":")).encode())

    content = part({"alg": "HS256", "typ": "JWT"}) + "." + part({
        "version": "1.0",
        "appID": app_id,
        "streamID": channel,
        "exp": int(time.time()) + lifetime,
        "action": "pub",
        "enableSubAuth": True,
    })
    signature = hmac.new(certificate.encode(), content.encode(), hashlib.sha256).digest()
    return f"{content}.{_b64url(signature)}"


def whip_url(base_url: str, channel: str, account: str) -> str:
    """Duplex endpoint for a string account. The agent must then be started with string uids too:
    with a numeric Uid the user joins the channel but no audio flows either way (seen 2026-11-29)."""
    return f"{base_url.rstrip('/')}/pub/{quote(channel, safe='')}?stringuid={quote(account, safe='')}&duplex=true"
