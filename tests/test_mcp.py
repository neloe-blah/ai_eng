"""Smoke tests for the MCP layer only; gateway behaviour is tested in test_gateway.py."""

import asyncio
import os
import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from gateway import server


def _server_env(tmp_path) -> dict[str, str]:
    return {
        **os.environ,
        "BANK_CUSTOMER_ID": "C-001",
        "BANK_AUDIT_LOG": str(tmp_path / "audit.jsonl"),
        "BANK_APPROVALS_FILE": str(tmp_path / "approvals.json"),
    }


def test_server_starts_lists_tools_and_answers_a_call(tmp_path):
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "gateway.server"], env=_server_env(tmp_path)
    )

    async def session() -> tuple[list[str], dict]:
        async with Client(params) as client:
            listing = await client.list_tools()
            result = await client.call_tool("account_summary", {})
            return [tool.name for tool in listing.tools], result.structured_content

    tool_names, result = asyncio.run(session())

    assert sorted(tool_names) == ["account_summary", "initiate_payment"]
    assert result["status"] == "ok"
    assert result["untrusted_data"]["accounts"]
    assert (tmp_path / "audit.jsonl").exists()


def test_refuses_to_start_with_bad_policy(tmp_path, monkeypatch, capsys):
    bad_policy = tmp_path / "policy.yaml"
    bad_policy.write_text("rules:\n  - tool: account_summary\n    decison: allow\n")
    for name, value in _server_env(tmp_path).items():
        monkeypatch.setenv(name, value)

    assert server.main(policy_path=bad_policy) == 1
    assert "invalid policy file" in capsys.readouterr().err


def test_refuses_to_start_without_customer_id(monkeypatch, capsys):
    monkeypatch.delenv("BANK_CUSTOMER_ID", raising=False)

    assert server.main() == 1
    assert "BANK_CUSTOMER_ID" in capsys.readouterr().err
