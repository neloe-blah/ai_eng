from pathlib import Path

import pytest

from gateway.policy import PolicyError, load_policy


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
