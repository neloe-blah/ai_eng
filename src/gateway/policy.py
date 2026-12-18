"""Load the YAML policy strictly and evaluate tool calls against it."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from gateway.models import Decision, Policy, PolicyRule

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[2] / "policy.yaml"


class PolicyError(ValueError):
    """Raised when the policy file is missing, malformed or has unknown settings."""


def load_policy(path: Path = DEFAULT_POLICY_PATH) -> Policy:
    """Read and validate the policy file; any problem is a startup error."""
    try:
        raw_policy = yaml.safe_load(path.read_text(encoding="utf-8"))
        return Policy.model_validate(raw_policy)
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise PolicyError(f"invalid policy file {path}: {error}") from error


def _rule_matches(
    rule: PolicyRule,
    tool: str,
    has_read_summary: bool,
    payee_saved: bool | None,
    amount_cents: int | None,
) -> bool:
    if rule.tool != tool:
        return False
    if rule.after_reading_summary is not None and rule.after_reading_summary != has_read_summary:
        return False
    if rule.payee_saved is not None and rule.payee_saved != payee_saved:
        return False
    if rule.max_amount_cents is not None and (
        amount_cents is None or amount_cents > rule.max_amount_cents
    ):
        return False
    return True


def decide(
    policy: Policy,
    tool: str,
    *,
    has_read_summary: bool,
    payee_saved: bool | None = None,
    amount_cents: int | None = None,
) -> Decision:
    """Return the decision of the first matching rule, or deny if none match."""
    for rule in policy.rules:
        if _rule_matches(rule, tool, has_read_summary, payee_saved, amount_cents):
            return rule.decision
    return "deny"
