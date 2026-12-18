from gateway.approvals import create_ticket, list_tickets


def test_created_ticket_listed_as_pending(tmp_path):
    approvals_path = tmp_path / "approvals.json"
    ticket = create_ticket(approvals_path, "C-001", "A-001", "P-999", 5_000)
    assert list_tickets(approvals_path, status="pending") == [ticket]
    assert ticket.status == "pending"
