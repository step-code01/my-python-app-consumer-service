"""Checkout payment creation client calling PaymentsCo API."""

from __future__ import annotations

from typing import Any

import requests

BASE_URL = "https://api.paymentsco.com"


def create_payment(
    amount: int,
    api_key: str = "demo_key",
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Create a new payment charge via POST /v1/payments."""
    response = requests.post(
        f"{BASE_URL}/v1/payments",
        json={"amount": amount, "currency": "USD"},
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
