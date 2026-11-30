import base64, hashlib, hmac, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from whip import create_whip_token, whip_url  # noqa: E402

APP_ID, CERT = "0123456789abcdef0123456789abcdef", "fedcba9876543210fedcba9876543210"


def _decode(part):
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def test_whip_token_is_an_hs256_jwt_signed_with_the_certificate():
    header, payload, signature = create_whip_token(APP_ID, CERT, "room", lifetime=60).split(".")
    assert _decode(header) == {"alg": "HS256", "typ": "JWT"}
    claims = _decode(payload)
    assert (claims["appID"], claims["streamID"], claims["action"]) == (APP_ID, "room", "pub")
    assert "uid" not in claims  # string mode: the account is in the URL
    expected = hmac.new(CERT.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    assert base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)) == expected


def test_whip_url_carries_the_string_account_and_asks_for_duplex():
    assert whip_url("https://gw.example/", "room 1", "4242") == (
        "https://gw.example/pub/room%201?stringuid=4242&duplex=true"
    )
