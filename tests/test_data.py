import pytest

from gateway.data import UnknownCustomerError, customer_view, load_bank


def test_unknown_customer_id_raises():
    with pytest.raises(UnknownCustomerError):
        customer_view(load_bank(), "C-404")


def test_customer_view_excludes_other_customers_data():
    bank = load_bank()
    view = customer_view(bank, "C-001")

    other_account_ids = {a.account_id for a in bank.accounts if a.customer_id != "C-001"}
    other_payee_ids = {p.payee_id for p in bank.saved_payees if p.customer_id != "C-001"}
    assert other_account_ids and other_payee_ids  # fixture must contain another customer

    view_account_ids = {a.account_id for a in view.accounts}
    assert view_account_ids and view_account_ids.isdisjoint(other_account_ids)
    assert {p.payee_id for p in view.saved_payees}.isdisjoint(other_payee_ids)
    assert all(t.account_id in view_account_ids for t in view.transactions)
