"""Load mock bank data and scope it to a single customer."""

from pathlib import Path

from gateway.models import Bank, CustomerView

DEFAULT_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "bank.json"


class UnknownCustomerError(LookupError):
    """Raised when the configured customer id is not in the data."""


def load_bank(path: Path = DEFAULT_DATA_PATH) -> Bank:
    """Read and validate the mock bank JSON file."""
    return Bank.model_validate_json(path.read_text(encoding="utf-8"))


def customer_view(bank: Bank, customer_id: str) -> CustomerView:
    """Return only the accounts, payees and transactions owned by one customer."""
    customer = next((c for c in bank.customers if c.customer_id == customer_id), None)
    if customer is None:
        raise UnknownCustomerError(f"unknown customer id: {customer_id!r}")

    accounts = tuple(a for a in bank.accounts if a.customer_id == customer_id)
    owned_account_ids = {account.account_id for account in accounts}
    return CustomerView(
        customer=customer,
        accounts=accounts,
        saved_payees=tuple(p for p in bank.saved_payees if p.customer_id == customer_id),
        transactions=tuple(t for t in bank.transactions if t.account_id in owned_account_ids),
    )
