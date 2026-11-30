"""Payment listing client calling PaymentsCo API."""

from __future__ import annotations

from typing import Any

import httpx

BASE_URL = "https://api.paymentsco.com"


def list_payments(
    limit: int = 10,
    api_key: str = "demo_key",
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Fetch recent payments filtered by currency."""
    response = httpx.get(
        f"{BASE_URL}/v1/payments",
        params={"currency": "usd", "limit": limit},
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
