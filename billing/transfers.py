"""Bank transfer client calling PaymentsCo API with a dynamic payload builder."""

from __future__ import annotations

from typing import Any

import requests

BASE_URL = "https://api.paymentsco.com"


def build_transfer_payload(amount: int, account_id: str) -> dict[str, Any]:
    """Construct transfer request payload dynamically at runtime."""
    return {
        "amount": amount,
        "account_id": account_id,
    }


def initiate_transfer(
    amount: int,
    account_id: str,
    api_key: str = "demo_key",
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Initiate a bank transfer via POST /v1/transfers."""
    payload = build_transfer_payload(amount=amount, account_id=account_id)
    response = requests.post(
        f"{BASE_URL}/v1/transfers",
        json=payload,
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
