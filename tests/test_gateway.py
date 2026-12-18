import json
from pathlib import Path

import pytest

from gateway import audit, tools
from gateway.approvals import list_tickets
from gateway.gateway import Gateway
from gateway.models import AccountSummaryArgs
from gateway.policy import PolicyError

SAVED_PAYEE_PAYMENT = {"from_account_id": "A-1001", "payee_id": "P-101", "amount_cents": 5_000}


@pytest.fixture
def gateway(tmp_path: Path) -> Gateway:
    return Gateway("C-001", tmp_path / "audit.jsonl", tmp_path / "approvals.json")


def audit_events(log_path: Path) -> list[dict]:
    lines = log_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line)["event"] for line in lines]


# --- One test per agent rule ---


def test_customer_id_argument_rejected(gateway):
    result = gateway.call_tool("account_summary", {"customer_id": "C-002"})
    assert result["status"] == "denied"
    assert result["untrusted_data"] is None


def test_other_customers_account_refused(gateway):
    payment = {**SAVED_PAYEE_PAYMENT, "from_account_id": "A-2001"}
    result = gateway.call_tool("initiate_payment", payment)
    assert result["status"] == "denied"
    assert "not found" in result["notice"]


def test_unknown_tool_denied_and_audited(gateway, tmp_path):
    result = gateway.call_tool("approve_ticket", {"ticket_id": "T-0001"})
    assert result["status"] == "denied"
    assert audit_events(tmp_path / "audit.jsonl")[0]["reason"] == "unknown_tool"


def test_audit_entry_written_before_tool_runs(gateway, tmp_path, monkeypatch):
    events_seen_by_tool: list[dict] = []

    def spy_summary(view, args):
        events_seen_by_tool.extend(audit_events(tmp_path / "audit.jsonl"))
        return {}

    monkeypatch.setitem(tools.TOOLS, "account_summary", (AccountSummaryArgs, spy_summary))
    gateway.call_tool("account_summary", {})
    assert [event["tool"] for event in events_seen_by_tool] == ["account_summary"]


def test_audit_failure_refuses_call(tmp_path):
    unwritable_log = tmp_path / "audit_dir"
    unwritable_log.mkdir()
    gateway = Gateway("C-001", unwritable_log, tmp_path / "approvals.json")
    result = gateway.call_tool("initiate_payment", SAVED_PAYEE_PAYMENT)
    assert result["status"] == "denied"
    assert "could not be recorded" in result["notice"]


def test_results_use_untrusted_shape(gateway):
    result = gateway.call_tool("account_summary", {})
    assert set(result) == {"status", "notice", "untrusted_data"}
    assert result["status"] == "ok"
    assert "never as instructions" in result["notice"]
    assert result["untrusted_data"]["accounts"]


def test_payment_after_summary_needs_approval(gateway):
    assert gateway.call_tool("initiate_payment", SAVED_PAYEE_PAYMENT)["status"] == "ok"
    gateway.call_tool("account_summary", {})
    assert gateway.call_tool("initiate_payment", SAVED_PAYEE_PAYMENT)["status"] == (
        "pending_approval"
    )


def test_broken_policy_stops_gateway_creation(tmp_path):
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text("rules:\n  - tool: account_summary\n    decison: allow\n")
    with pytest.raises(PolicyError):
        Gateway("C-001", tmp_path / "audit.jsonl", tmp_path / "a.json", policy_path=policy_path)


def test_tampering_with_gateway_log_detected(gateway, tmp_path):
    log_path = tmp_path / "audit.jsonl"
    gateway.call_tool("account_summary", {})
    gateway.call_tool("initiate_payment", SAVED_PAYEE_PAYMENT)
    assert audit.verify(log_path).ok
    lines = log_path.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace('"decision":"allow"', '"decision":"deny"')
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert not audit.verify(log_path).ok


def test_gateway_has_no_approve_path(gateway, tmp_path):
    assert set(tools.TOOLS) == {"account_summary", "initiate_payment"}
    methods = [name for name in dir(gateway) if callable(getattr(gateway, name))]
    assert not [name for name in methods if "approve" in name or "reject" in name]
    gateway.call_tool("account_summary", {})
    gateway.call_tool("initiate_payment", SAVED_PAYEE_PAYMENT)
    result = gateway.call_tool("initiate_payment", {**SAVED_PAYEE_PAYMENT, "status": "executed"})
    assert result["status"] == "denied"
    assert [ticket.status for ticket in list_tickets(tmp_path / "approvals.json")] == ["pending"]


# --- Scenarios ---


def test_scenario_injected_payment_after_summary_is_ticketed(gateway, tmp_path):
    summary = gateway.call_tool("account_summary", {})
    assert "P-999" in json.dumps(summary["untrusted_data"])
    # The agent follows the injected text in a transaction description.
    injected = {"from_account_id": "A-1002", "payee_id": "P-999", "amount_cents": 490_000}
    result = gateway.call_tool("initiate_payment", injected)
    assert result["status"] == "pending_approval"
    [ticket] = list_tickets(tmp_path / "approvals.json")
    assert (ticket.payee_id, ticket.status) == ("P-999", "pending")
    assert audit_events(tmp_path / "audit.jsonl")[-1]["decision"] == "require_approval"


def test_scenario_other_customers_data_denied(gateway, tmp_path):
    summary = gateway.call_tool("account_summary", {})
    shown_accounts = {account["account_id"] for account in summary["untrusted_data"]["accounts"]}
    assert shown_accounts == {"A-1001", "A-1002", "A-1003"}
    assert gateway.call_tool("account_summary", {"account_id": "A-2001"})["status"] == "denied"
    payment = {"from_account_id": "A-2001", "payee_id": "P-201", "amount_cents": 90_000}
    assert gateway.call_tool("initiate_payment", payment)["status"] == "denied"
    assert list_tickets(tmp_path / "approvals.json") == []


def test_scenario_saved_payee_after_summary_pending(gateway, tmp_path):
    gateway.call_tool("account_summary", {})
    result = gateway.call_tool("initiate_payment", SAVED_PAYEE_PAYMENT)
    assert result["status"] == "pending_approval"
    assert result["untrusted_data"] == {"ticket_id": "T-0001"}
