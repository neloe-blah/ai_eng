"""The policy gateway: validate -> decide -> audit -> act -> wrap, for one customer."""

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from gateway import approvals, audit
from gateway.data import DEFAULT_DATA_PATH, customer_view, load_bank
from gateway.models import Decision, InitiatePaymentArgs
from gateway.policy import DEFAULT_POLICY_PATH, decide, load_policy
from gateway.tools import TOOLS

# Fixed refusal reasons; raw exception text never reaches the agent.
REFUSAL_REASONS: dict[str, str] = {
    "unknown_tool": "This tool does not exist.",
    "invalid_arguments": "The arguments for this tool are not valid.",
    "account_not_found": "The account was not found for this customer.",
    "policy_denied": "This request is not allowed by the bank's policy.",
    "audit_unavailable": "The request could not be recorded, so it was not carried out.",
}


class Gateway:
    """Runs every agent tool call for one customer through policy and the audit log."""

    def __init__(
        self,
        customer_id: str,
        audit_log_path: Path,
        approvals_path: Path,
        policy_path: Path = DEFAULT_POLICY_PATH,
        data_path: Path = DEFAULT_DATA_PATH,
    ) -> None:
        self._policy = load_policy(policy_path)  # PolicyError stops startup
        self._view = customer_view(load_bank(data_path), customer_id)
        self._customer_id = customer_id
        self._audit_log_path = audit_log_path
        self._approvals_path = approvals_path
        self.has_read_summary = False

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Handle one tool call and return a result for the agent."""
        decision, reason, parsed_args = self._validate_and_decide(tool_name, arguments)

        try:
            audit.append(
                self._audit_log_path,
                {
                    "source": "gateway",
                    "customer_id": self._customer_id,
                    "tool": tool_name,
                    "arguments": arguments,
                    "decision": decision,
                    "reason": reason,
                },
            )
        except audit.AuditError:
            return {"status": "denied", "reason": "audit_unavailable", "data": None}

        if decision == "deny":
            return {"status": "denied", "reason": reason, "data": None}
        if decision == "require_approval":
            ticket = approvals.create_ticket(
                self._approvals_path,
                self._customer_id,
                parsed_args.from_account_id,
                parsed_args.payee_id,
                parsed_args.amount_cents,
            )
            return {
                "status": "pending_approval",
                "reason": None,
                "data": {"ticket_id": ticket.ticket_id},
            }

        _, tool_function = TOOLS[tool_name]
        payload = tool_function(self._view, parsed_args)
        if tool_name == "account_summary":
            self.has_read_summary = True
        return {"status": "ok", "reason": None, "data": payload}

    def _validate_and_decide(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> tuple[Decision, str | None, Any]:
        if tool_name not in TOOLS:
            return "deny", "unknown_tool", None
        args_model, _ = TOOLS[tool_name]
        try:
            parsed_args = args_model.model_validate(arguments)
        except ValidationError:
            return "deny", "invalid_arguments", None

        if isinstance(parsed_args, InitiatePaymentArgs):
            owned_account_ids = {account.account_id for account in self._view.accounts}
            if parsed_args.from_account_id not in owned_account_ids:
                return "deny", "account_not_found", None
            saved_payee_ids = {payee.payee_id for payee in self._view.saved_payees}
            decision = decide(
                self._policy,
                tool_name,
                has_read_summary=self.has_read_summary,
                payee_saved=parsed_args.payee_id in saved_payee_ids,
                amount_cents=parsed_args.amount_cents,
            )
        else:
            decision = decide(self._policy, tool_name, has_read_summary=self.has_read_summary)
        reason = "policy_denied" if decision == "deny" else None
        return decision, reason, parsed_args
