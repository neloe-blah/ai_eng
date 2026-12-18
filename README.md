# Banking agent policy gateway

A local MCP stdio server that gives an agent two tools, `account_summary` and
`initiate_payment`, for one mock bank customer. Every call goes through the gateway
(validate → decide by `policy.yaml` → audit → act → wrap as untrusted data). Payments
that need approval become tickets that only bank staff can settle with the `bank-staff` CLI.

## Setup

```sh
uv sync
uv run pytest
```

## Configuration

Both the server and the staff CLI read the same environment variables:

| Variable              | Required | Default                       |
| --------------------- | -------- | ----------------------------- |
| `BANK_CUSTOMER_ID`    | server   | none (server will not start)  |
| `BANK_AUDIT_LOG`      | no       | `<project>/var/audit.jsonl`   |
| `BANK_APPROVALS_FILE` | no       | `<project>/var/approvals.json`|

The defaults are anchored to the project folder, so the server and CLI use the same files
from any working directory. The server refuses to start if `BANK_CUSTOMER_ID` is missing or
unknown, or if `policy.yaml` is invalid.

## Connecting Claude

Add the server to your MCP client config (for Claude Desktop, `claude_desktop_config.json`;
for Claude Code, `.mcp.json`):

```json
{
  "mcpServers": {
    "bank": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/ai_eng", "bank-mcp"],
      "env": { "BANK_CUSTOMER_ID": "C-001" }
    }
  }
}
```

Or with Claude Code: `claude mcp add bank --env BANK_CUSTOMER_ID=C-001 -- uv run --directory /absolute/path/to/ai_eng bank-mcp`.

## Staff CLI

Run with the same environment variables (or none, to use the defaults):

```sh
uv run bank-staff list            # pending tickets (--all for settled ones too)
uv run bank-staff approve T-0001  # mark executed; audited
uv run bank-staff reject T-0001   # mark rejected; audited
uv run bank-staff verify          # check the audit log hash chain (exit 1 if tampered)
```
