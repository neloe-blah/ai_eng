"""MCP stdio server: a thin layer that passes every tool call to the gateway unchanged."""

import json
import os
import sys
from pathlib import Path

import anyio
import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from gateway import config
from gateway.data import UnknownCustomerError
from gateway.gateway import Gateway
from gateway.policy import DEFAULT_POLICY_PATH, PolicyError
from gateway.tools import TOOLS


def build_server(gateway: Gateway) -> Server:
    """Expose the gateway's tools; schemas come from the gateway's own argument models."""
    tool_listing = [
        types.Tool(
            name=tool_name,
            description=(tool_function.__doc__ or "").strip(),
            input_schema=args_model.model_json_schema(),
        )
        for tool_name, (args_model, tool_function) in TOOLS.items()
    ]

    async def list_tools(
        context: object, params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        return types.ListToolsResult(tools=tool_listing)

    async def call_tool(
        context: object, params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        result = gateway.call_tool(params.name, params.arguments or {})
        return types.CallToolResult(
            content=[types.TextContent(text=json.dumps(result))],
            structured_content=result,
        )

    return Server("bank-gateway", on_list_tools=list_tools, on_call_tool=call_tool)


async def _serve(server: Server) -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main(policy_path: Path = DEFAULT_POLICY_PATH) -> int:
    """Build the gateway from env vars, failing fast on a bad setup, then serve over stdio."""
    customer_id = os.environ.get("BANK_CUSTOMER_ID")
    if not customer_id:
        print("error: BANK_CUSTOMER_ID is not set", file=sys.stderr)
        return 1
    try:
        gateway = Gateway(
            customer_id,
            config.audit_log_path(),
            config.approvals_path(),
            policy_path=policy_path,
        )
    except (PolicyError, UnknownCustomerError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    anyio.run(_serve, build_server(gateway))
    return 0


if __name__ == "__main__":
    sys.exit(main())
