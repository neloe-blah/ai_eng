"""The two agent tools, as plain functions over one customer's scoped data."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from gateway.models import AccountSummaryArgs, CustomerView, InitiatePaymentArgs


def account_summary(view: CustomerView, args: AccountSummaryArgs) -> dict[str, Any]:
    """Balances and transactions for the customer's own accounts."""
    return {
        "accounts": [
            {
                "account_id": account.account_id,
                "name": account.name,
                "balance_cents": account.balance_cents,
                "transactions": [
                    {
                        "transaction_id": transaction.transaction_id,
                        "date": transaction.date.isoformat(),
                        "amount_cents": transaction.amount_cents,
                        "description": transaction.description,
                    }
                    for transaction in view.transactions
                    if transaction.account_id == account.account_id
                ],
            }
            for account in view.accounts
        ]
    }


def initiate_payment(view: CustomerView, args: InitiatePaymentArgs) -> dict[str, Any]:
    """Record a payment as executed; mock balances do not change."""
    return {
        "payment_status": "executed",
        "from_account_id": args.from_account_id,
        "payee_id": args.payee_id,
        "amount_cents": args.amount_cents,
    }


ToolFunction = Callable[[CustomerView, Any], dict[str, Any]]

TOOLS: dict[str, tuple[type[BaseModel], ToolFunction]] = {
    "account_summary": (AccountSummaryArgs, account_summary),
    "initiate_payment": (InitiatePaymentArgs, initiate_payment),
}
