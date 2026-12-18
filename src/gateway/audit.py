"""Hash-chained JSON-lines audit log: each line carries the sha256 of the line before it."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

GENESIS_HASH = "0" * 64


class AuditError(RuntimeError):
    """Raised when an entry cannot be written to the audit log."""


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    entries_checked: int
    first_bad_line: int | None = None
    reason: str | None = None


def _hash_line(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def _last_line_hash(path: Path) -> str:
    if not path.exists():
        return GENESIS_HASH
    lines = path.read_text(encoding="utf-8").splitlines()
    return _hash_line(lines[-1]) if lines else GENESIS_HASH


def append(path: Path, event: dict[str, Any]) -> dict[str, Any]:
    """Append one event, chained to the previous line; raise AuditError on any failure."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "prev_hash": _last_line_hash(path),
            "event": event,
        }
        line = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        with path.open("a", encoding="utf-8") as log_file:
            log_file.write(line + "\n")
            log_file.flush()
    except (OSError, TypeError, ValueError) as error:
        raise AuditError(f"could not write audit log {path}: {error}") from error
    return entry


def verify(path: Path) -> VerifyResult:
    """Check every line links to the hash of the line before it."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    expected_hash = GENESIS_HASH
    for line_number, line in enumerate(lines, start=1):
        try:
            prev_hash = json.loads(line)["prev_hash"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return VerifyResult(False, line_number - 1, line_number, "line is not a valid entry")
        if prev_hash != expected_hash:
            return VerifyResult(False, line_number - 1, line_number, "hash chain broken")
        expected_hash = _hash_line(line)
    return VerifyResult(True, len(lines))
