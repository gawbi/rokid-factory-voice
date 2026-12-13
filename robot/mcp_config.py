"""Typed MCP server configuration builder."""
from typing import List, Optional

from agora_agent.agentkit import McpServerConfig

# A name here that the server does not expose hangs the agent silently:
# check against tools/list before changing.
FACTORY_TOOLS = ["get_factory_status", "move_robot", "start_order", "stop_all", "dispatch_fire_robot", "set_incident"]


def build_mcp_servers(
    endpoint: str, name: str = "factory", token: Optional[str] = None
) -> List[McpServerConfig]:
    # The SDK supplies streamable_http when transport is omitted.
    return [
        McpServerConfig(
            name=name,
            endpoint=endpoint,
            allowed_tools=FACTORY_TOOLS,
            timeout_ms=10000,
            # The Ubuntu factory server rejects calls without this; the local mock ignores it.
            headers={"Authorization": f"Bearer {token}"} if token else None,
        )
    ]
