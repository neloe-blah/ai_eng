"""Pydantic models shared across the gateway."""

from datetime import date

from pydantic import BaseModel, ConfigDict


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
