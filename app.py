"""Entrypoint orchestrating PaymentsCo billing operations."""

from __future__ import annotations

from billing.charges import cancel_charge
from billing.checkout import create_payment
from billing.payments import list_payments
from billing.transfers import initiate_transfer


def run_billing_cycle() -> dict[str, object]:
    """Run charge creation, listing, cancellation, and transfer operations."""
    created = create_payment(amount=2500)
    payments = list_payments(limit=5)
    cancelled = cancel_charge(charge_id="ch_demo_001")
    transfer = initiate_transfer(amount=10000, account_id="acct_demo_01")
    return {
        "created": created,
        "payments": payments,
        "cancelled": cancelled,
        "transfer": transfer,
    }


if __name__ == "__main__":
    print(run_billing_cycle())
