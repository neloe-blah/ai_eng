"""Approval tickets in a JSON file shared by the gateway and the staff CLI."""

import json
from pathlib import Path

from pydantic import TypeAdapter

from gateway.models import ApprovalTicket, TicketStatus

_TICKETS = TypeAdapter(list[ApprovalTicket])


class TicketError(ValueError):
    """Raised for an unknown ticket or a ticket that is no longer pending."""


def list_tickets(path: Path, status: TicketStatus | None = None) -> list[ApprovalTicket]:
    """All tickets in file order, optionally only those with the given status."""
    if not path.exists():
        return []
    tickets = _TICKETS.validate_json(path.read_text(encoding="utf-8"))
    return [ticket for ticket in tickets if status is None or ticket.status == status]


def _save(path: Path, tickets: list[ApprovalTicket]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    payload = [ticket.model_dump() for ticket in tickets]
    temp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temp_path.replace(path)


def create_ticket(
    path: Path, customer_id: str, from_account_id: str, payee_id: str, amount_cents: int
) -> ApprovalTicket:
    """Add a pending ticket and return it."""
    tickets = list_tickets(path)
    ticket = ApprovalTicket(
        ticket_id=f"T-{len(tickets) + 1:04d}",
        customer_id=customer_id,
        from_account_id=from_account_id,
        payee_id=payee_id,
        amount_cents=amount_cents,
    )
    _save(path, [*tickets, ticket])
    return ticket


def set_status(path: Path, ticket_id: str, status: TicketStatus) -> ApprovalTicket:
    """Settle a pending ticket as executed or rejected."""
    if status == "pending":
        raise TicketError("a ticket cannot be set back to pending")
    tickets = list_tickets(path)
    for index, ticket in enumerate(tickets):
        if ticket.ticket_id != ticket_id:
            continue
        if ticket.status != "pending":
            raise TicketError(f"ticket {ticket_id} is already {ticket.status}")
        tickets[index] = ticket.model_copy(update={"status": status})
        _save(path, tickets)
        return tickets[index]
    raise TicketError(f"unknown ticket {ticket_id}")
