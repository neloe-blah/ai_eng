from pathlib import Path

import pytest

from gateway.models import Policy, PolicyRule
from gateway.policy import PolicyError, decide, load_policy


def write_policy(tmp_path: Path, text: str) -> Path:
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text(text, encoding="utf-8")
    return policy_path


def test_unknown_key_fails_load(tmp_path):
    policy_path = write_policy(
        tmp_path,
        "rules:\n  - tool: initiate_payment\n    payee_saveed: true\n    decision: allow\n",
    )
    with pytest.raises(PolicyError, match="payee_saveed"):
        load_policy(policy_path)


def test_bad_decision_value_fails_load(tmp_path):
    policy_path = write_policy(
        tmp_path, "rules:\n  - tool: account_summary\n    decision: yes_please\n"
    )
    with pytest.raises(PolicyError, match="rules.0.decision"):
        load_policy(policy_path)


def test_condition_unsupported_by_tool_fails_load(tmp_path):
    policy_path = write_policy(
        tmp_path,
        "rules:\n  - tool: account_summary\n    max_amount_cents: 100\n    decision: allow\n",
    )
    with pytest.raises(PolicyError, match="max_amount_cents"):
        load_policy(policy_path)


def test_read_summary_rule_beats_saved_payee_allow():
    decision = decide(
        load_policy(),
        "initiate_payment",
        has_read_summary=True,
        payee_saved=True,
        amount_cents=5_000,
    )
    assert decision == "require_approval"


@pytest.mark.parametrize(
    ("amount_cents", "expected"),
    [(100_000, "allow"), (100_001, "require_approval")],
)
def test_saved_payee_limit_is_inclusive(amount_cents, expected):
    decision = decide(
        load_policy(),
        "initiate_payment",
        has_read_summary=False,
        payee_saved=True,
        amount_cents=amount_cents,
    )
    assert decision == expected


def test_unmatched_call_is_denied():
    summary_only = Policy(rules=(PolicyRule(tool="account_summary", decision="allow"),))
    decision = decide(
        summary_only,
        "initiate_payment",
        has_read_summary=False,
        payee_saved=True,
        amount_cents=100,
    )
    assert decision == "deny"
    assert decide(load_policy(), "transfer_everything", has_read_summary=False) == "deny"
