"""Pydantic models shared across the gateway."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    """Base model: no unknown fields, no type coercion, immutable."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Customer(StrictModel):
    customer_id: str
    name: str


class Account(StrictModel):
    account_id: str
    customer_id: str
    name: str
    balance_cents: int


class SavedPayee(StrictModel):
    payee_id: str
    customer_id: str
    name: str


class Transaction(StrictModel):
    transaction_id: str
    account_id: str
    date: date
    amount_cents: int
    description: str


class Bank(StrictModel):
    """The whole mock data set, as loaded from JSON."""

    customers: tuple[Customer, ...]
    accounts: tuple[Account, ...]
    saved_payees: tuple[SavedPayee, ...]
    transactions: tuple[Transaction, ...]


class CustomerView(StrictModel):
    """Everything one customer may see; the only data tools work from."""

    customer: Customer
    accounts: tuple[Account, ...]
    saved_payees: tuple[SavedPayee, ...]
    transactions: tuple[Transaction, ...]


ToolName = Literal["account_summary", "initiate_payment"]
Decision = Literal["allow", "deny", "require_approval"]

# Conditions each tool's calls can be matched on; others would never match.
CONDITIONS_BY_TOOL: dict[str, frozenset[str]] = {
    "account_summary": frozenset({"after_reading_summary"}),
    "initiate_payment": frozenset({"after_reading_summary", "payee_saved", "max_amount_cents"}),
}


class PolicyRule(StrictModel):
    """One policy rule. A condition left out (None) matches any value."""

    tool: ToolName
    after_reading_summary: bool | None = None
    payee_saved: bool | None = None
    max_amount_cents: int | None = Field(default=None, gt=0)
    decision: Decision

    @model_validator(mode="after")
    def _conditions_apply_to_tool(self) -> "PolicyRule":
        set_conditions = {
            name
            for name in ("after_reading_summary", "payee_saved", "max_amount_cents")
            if getattr(self, name) is not None
        }
        unsupported = set_conditions - CONDITIONS_BY_TOOL.get(self.tool, frozenset())
        if unsupported:
            raise ValueError(f"{self.tool} rules cannot use: {', '.join(sorted(unsupported))}")
        return self


class Policy(StrictModel):
    """An ordered list of rules; the first matching rule wins."""

    # strict=False only lets the YAML list become a tuple; each rule stays strict.
    rules: tuple[PolicyRule, ...] = Field(min_length=1, strict=False)


TicketStatus = Literal["pending", "executed", "rejected"]


class ApprovalTicket(StrictModel):
    """A payment waiting for (or settled by) a staff decision."""

    ticket_id: str
    customer_id: str
    from_account_id: str
    payee_id: str
    amount_cents: int = Field(gt=0)
    status: TicketStatus = "pending"


class AccountSummaryArgs(StrictModel):
    """account_summary takes no arguments (and never a customer id)."""


class InitiatePaymentArgs(StrictModel):
    """Arguments for initiate_payment; ownership is checked by the gateway."""

    from_account_id: str
    payee_id: str = Field(pattern=r"^P-\d+$")
    amount_cents: int = Field(gt=0)
