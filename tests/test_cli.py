import json

from gateway.approvals import create_ticket, list_tickets
from gateway.audit import verify
from gateway.cli import main


def _paths(tmp_path):
    audit_log = tmp_path / "audit.jsonl"
    approvals_file = tmp_path / "approvals.json"
    flags = ["--audit-log", str(audit_log), "--approvals-file", str(approvals_file)]
    return audit_log, approvals_file, flags


def test_approve_marks_executed_and_audits(tmp_path):
    audit_log, approvals_file, flags = _paths(tmp_path)
    ticket = create_ticket(approvals_file, "C-001", "A-001", "P-999", 5_000)

    assert main([*flags, "approve", ticket.ticket_id]) == 0

    assert list_tickets(approvals_file)[0].status == "executed"
    entries = [json.loads(line) for line in audit_log.read_text().splitlines()]
    assert entries[-1]["event"] == {
        "source": "staff_cli",
        "action": "approve",
        "ticket_id": ticket.ticket_id,
    }
    assert verify(audit_log).ok


def test_reject_marks_rejected(tmp_path):
    audit_log, approvals_file, flags = _paths(tmp_path)
    ticket = create_ticket(approvals_file, "C-001", "A-001", "P-999", 5_000)

    assert main([*flags, "reject", ticket.ticket_id]) == 0

    assert list_tickets(approvals_file)[0].status == "rejected"
    assert main([*flags, "approve", ticket.ticket_id]) == 1  # settled tickets stay settled


def test_verify_fails_on_tampered_log(tmp_path, capsys):
    audit_log, approvals_file, flags = _paths(tmp_path)
    for _ in range(2):
        ticket = create_ticket(approvals_file, "C-001", "A-001", "P-999", 5_000)
        main([*flags, "approve", ticket.ticket_id])
    assert main([*flags, "verify"]) == 0

    lines = audit_log.read_text().splitlines()
    lines[0] = lines[0].replace("approve", "reject")
    audit_log.write_text("\n".join(lines) + "\n")

    assert main([*flags, "verify"]) == 1
    assert "line 2" in capsys.readouterr().err
