import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import mcp_config as cfg  # noqa: E402

def test_build_mcp_servers():
    s = cfg.build_mcp_servers("https://x.ngrok-free.dev/mcp")
    assert len(s) == 1
    assert s[0].name == "factory"
    assert s[0].allowed_tools == cfg.FACTORY_TOOLS
    assert s[0].endpoint == "https://x.ngrok-free.dev/mcp"
    assert s[0].transport is None
    assert s[0].headers is None

def test_build_mcp_servers_sends_token():
    s = cfg.build_mcp_servers("https://x/mcp", token="t")
    assert s[0].headers == {"Authorization": "Bearer t"}

def test_build_mcp_servers_custom_name():
    s = cfg.build_mcp_servers("https://x/mcp", name="weather")
    assert s[0].name == "weather"
    assert s[0].transport is None
