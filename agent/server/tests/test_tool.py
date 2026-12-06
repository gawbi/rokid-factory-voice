import asyncio
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import mcp_server as srv  # noqa: E402
import mcp_config as cfg  # noqa: E402


def test_tool_names_match_allowed_tools():
    tools = asyncio.run(srv.mcp.list_tools())
    assert sorted(t.name for t in tools) == sorted(cfg.FACTORY_TOOLS)


def test_move_robot_only_accepts_abc():
    tools = asyncio.run(srv.mcp.list_tools())
    move = next(t for t in tools if t.name == "move_robot")
    assert move.inputSchema["properties"]["station"]["enum"] == ["A", "B", "C"]


def test_move_stop_and_incident(monkeypatch):
    moving = srv.move_robot("B")
    assert (moving["moving"], moving["robot_at"], moving["target"]) == (True, None, "B")
    stopped = srv.stop_all()
    assert (stopped["moving"], stopped["halted"]) == (False, True)
    assert stopped["summary"].startswith("정지했습니다.")

    srv.move_robot("C")
    srv._state["arrive_at"] = 0
    arrived = srv.get_factory_status()
    assert (arrived["robot_at"], arrived["moving"], arrived["halted"]) == ("C", False, False)

    assert srv.set_incident("A", "고장")["incidents"] == {"A": "고장"}
    assert srv.set_incident("A", "정상")["incidents"] == {}

    order = srv.start_order()
    assert (order["order"], order["cargo"]) == ("deliver", "loaded")
    assert order["version"] != arrived["version"]  # the HUD long-polls on this
    assert srv.stop_all()["cargo"] == "empty"


def test_dispatch_fire_robot_only_sends_a_waiting_fire():
    srv.set_fire(None)
    assert srv.dispatch_fire_robot()["summary"] == "지금은 화재가 없습니다."
    assert srv.set_fire("load_arm")["fire"]["phase"] == "waiting"
    assert srv.dispatch_fire_robot()["fire"]["phase"] == "dispatched"
    assert srv.dispatch_fire_robot()["summary"] == "소방 로봇은 이미 출동했습니다."
    srv.set_fire(None)
