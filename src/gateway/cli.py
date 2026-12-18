"""Staff CLI: list, approve and reject payment tickets; verify the audit log."""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from gateway import approvals, audit
from gateway.models import TicketStatus

DEFAULT_AUDIT_LOG = "var/audit.jsonl"
DEFAULT_APPROVALS_FILE = "var/approvals.json"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bank-staff", description=__doc__)
    parser.add_argument(
        "--audit-log",
        type=Path,
        default=Path(os.environ.get("BANK_AUDIT_LOG", DEFAULT_AUDIT_LOG)),
    )
    parser.add_argument(
        "--approvals-file",
        type=Path,
        default=Path(os.environ.get("BANK_APPROVALS_FILE", DEFAULT_APPROVALS_FILE)),
    )
    commands = parser.add_subparsers(dest="command", required=True)
    list_command = commands.add_parser("list", help="show tickets")
    list_command.add_argument("--all", action="store_true", help="include settled tickets")
    for name in ("approve", "reject"):
        settle_command = commands.add_parser(name, help=f"{name} a pending ticket")
        settle_command.add_argument("ticket_id")
    commands.add_parser("verify", help="check the audit log hash chain")
    return parser


def _list(approvals_path: Path, show_all: bool) -> int:
    tickets = approvals.list_tickets(approvals_path, status=None if show_all else "pending")
    if not tickets:
        print("no tickets")
    for ticket in tickets:
        print(
            f"{ticket.ticket_id}  {ticket.status:<8}  {ticket.customer_id}  "
            f"{ticket.from_account_id} -> {ticket.payee_id}  {ticket.amount_cents} cents"
        )
    return 0


def _settle(audit_log_path: Path, approvals_path: Path, ticket_id: str, action: str) -> int:
    """Approve (mark executed, no balance change) or reject; audited before the change."""
    new_status: TicketStatus = "executed" if action == "approve" else "rejected"
    pending_ids = {ticket.ticket_id for ticket in approvals.list_tickets(approvals_path, "pending")}
    if ticket_id not in pending_ids:
        print(f"error: {ticket_id} is not a pending ticket", file=sys.stderr)
        return 1
    try:
        audit.append(
            audit_log_path,
            {"source": "staff_cli", "action": action, "ticket_id": ticket_id},
        )
    except audit.AuditError as error:
        print(f"error: {error}; ticket left pending", file=sys.stderr)
        return 1
    ticket = approvals.set_status(approvals_path, ticket_id, new_status)
    print(f"{ticket.ticket_id} {ticket.status}")
    return 0


def _verify(audit_log_path: Path) -> int:
    result = audit.verify(audit_log_path)
    if result.ok:
        print(f"ok: {result.entries_checked} entries verified")
        return 0
    print(f"FAILED at line {result.first_bad_line}: {result.reason}", file=sys.stderr)
    return 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "list":
        return _list(args.approvals_file, args.all)
    if args.command == "verify":
        return _verify(args.audit_log)
    return _settle(args.audit_log, args.approvals_file, args.ticket_id, args.command)


if __name__ == "__main__":
    sys.exit(main())
