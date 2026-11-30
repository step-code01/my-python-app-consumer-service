"""Charge management client calling PaymentsCo API."""

from __future__ import annotations

from typing import Any

import requests

BASE_URL = "https://api.paymentsco.com"


def cancel_charge(
    charge_id: str,
    api_key: str = "demo_key",
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Cancel an existing charge via DELETE /v1/charges."""
    response = requests.delete(
        f"{BASE_URL}/v1/charges",
        json={"id": charge_id},
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
