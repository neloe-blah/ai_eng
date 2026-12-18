"""Runtime file locations shared by the MCP server and the staff CLI.

Both read the same env vars with the same defaults, so they always use the same files.
Defaults sit under the project's `var/` folder, whatever the working directory.
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AUDIT_LOG = PROJECT_ROOT / "var" / "audit.jsonl"
DEFAULT_APPROVALS_FILE = PROJECT_ROOT / "var" / "approvals.json"


def audit_log_path() -> Path:
    """Path from `BANK_AUDIT_LOG`, else the default."""
    return Path(os.environ.get("BANK_AUDIT_LOG", DEFAULT_AUDIT_LOG))


def approvals_path() -> Path:
    """Path from `BANK_APPROVALS_FILE`, else the default."""
    return Path(os.environ.get("BANK_APPROVALS_FILE", DEFAULT_APPROVALS_FILE))
