import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import mcp_server as srv  # noqa: E402
from fire_watch import announcement, announcements  # noqa: E402


def test_announces_fire_start_and_end_only():
    calm = srv.set_fire(None)
    assert announcement(None, calm) is None

    started = srv.set_fire("amr", "dispatched")
    assert announcement(None, started) == "운반 로봇에 화재가 발생해 소방 로봇이 출동했습니다."

    spraying = srv.set_fire("amr", "spraying")
    assert announcement(started["fire"], spraying) is None  # a middle phase is not worth interrupting for

    out = srv.set_fire("amr", "returning")
    assert announcement(spraying["fire"], out) == "소방 로봇이 운반 로봇의 불을 끄고 복귀하고 있습니다."
    assert announcement(out["fire"], out) is None  # said once

    assert srv.set_fire(None)["fire"] is None


def test_announcement_without_summary_uses_the_name():
    status = {"fire": {"robot": "load_arm", "name": "B 스테이션 로봇 팔", "phase": "dispatched"}}
    assert announcement(None, status) == "B 스테이션 로봇 팔에 화재가 발생했습니다."


def test_announcements_cover_every_conversation_language():
    started = {"fire": {"robot": "load_arm", "name": "B 스테이션 로봇 팔", "phase": "dispatched"}, "summary": ""}
    texts = announcements(None, started)
    assert texts["ko"] == "B 스테이션 로봇 팔에 화재가 발생했습니다."
    assert "robot arm at station B" in texts["en"] and "on fire" in texts["en"]
    assert "B站机械臂" in texts["zh"]
    out = {"fire": dict(started["fire"], phase="returning"), "summary": ""}
    assert "is out" in announcements(started["fire"], out)["en"]
    waiting = {"fire": dict(started["fire"], phase="waiting"), "summary": ""}
    assert "Shall I send" in announcements(None, waiting)["en"]  # a new fire asks before the fire robot goes
    assert announcements(waiting["fire"], started) is None  # the approval itself is answered by the tool, not announced
    assert announcements(None, {"fire": None}) is None
