import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pytest  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from voice import ASK_STATION, NOT_UNDERSTOOD, local_only, parse_command  # noqa: E402


@pytest.mark.parametrize("text, expected", [
    ("지금 공장 상황 어때?", ("get_factory_status", {})),
    ("로봇 어디 있어", ("get_factory_status", {})),
    ("로봇을 B로 보내", ("move_robot", {"station": "B"})),
    ("비로 보내", ("move_robot", {"station": "B"})),
    ("씨 스테이션으로 이동", ("move_robot", {"station": "C"})),
    ("a로", ("move_robot", {"station": "A"})),
    ("주문 시작해", ("start_order", {})),
    ("멈춰", ("stop_all", {})),
    ("B로 보내지 말고 정지", ("stop_all", {})),  # stop wins over everything else
    ("B에 정체 표시해", ("set_incident", {"station": "B", "kind": "정체"})),
    ("에이 스테이션 고장", ("set_incident", {"station": "A", "kind": "고장"})),
    ("C 정상으로 돌려", ("set_incident", {"station": "C", "kind": "정상"})),
    ("로봇을 D로 보내", (None, ASK_STATION)),
    ("창고로 이동해", (None, ASK_STATION)),
    ("준비로 보내", (None, ASK_STATION)),  # the "비" inside "준비" is not station B
    ("오늘 날씨 좋다", (None, NOT_UNDERSTOOD)),
])
def test_parse_command(text, expected):
    assert parse_command(text) == expected


@pytest.mark.parametrize("host, headers, allowed", [
    ("127.0.0.1", {}, True),
    ("::1", {}, True),
    ("192.168.0.7", {}, False),                              # someone else on the Wi-Fi
    ("127.0.0.1", {"x-forwarded-for": "203.0.113.9"}, False),  # came in through a tunnel
])
def test_local_only(host, headers, allowed):
    request = SimpleNamespace(client=SimpleNamespace(host=host), headers=headers)
    if allowed:
        local_only(request)
    else:
        with pytest.raises(HTTPException) as refused:
            local_only(request)
        assert refused.value.status_code == 403
