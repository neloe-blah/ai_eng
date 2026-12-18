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

## Example Usage

Client MCP request:
<img width="1545" height="386" alt="image" src="https://github.com/user-attachments/assets/b13e575e-48d5-4a3c-b9bf-cd9896831004" />

Staff CLI approval:
<img width="1406" height="157" alt="image" src="https://github.com/user-attachments/assets/4ec6e4bc-2a07-44fb-95fc-1e286cea17a3" />


## Known limitations

A local demo with mock data, built in a short dev cycle:

- **Mock money:** approving a ticket marks it `executed`, but no money moves, balances never change, and payments aren't checked against the balance.
- **No real auth:** the customer is set by `BANK_CUSTOMER_ID`, one per server process.
- **Session resets on restart:** restarting the server clears the "has read the summary" flag.
- **Approvals file:** no locking or retry protection; the agent can't check a ticket's status.
- **Audit log:** catches edited or deleted lines, but not lines cut off the end. With no secret key, anyone who can write the file can rebuild a valid chain.
- **Injection:** defended by untrusted-data labels and fixed policy rules only; nothing detects injected text.
- **Errors:** denials are normal results, not MCP errors, and a failed ticket write raises an error instead of returning a refusal.
