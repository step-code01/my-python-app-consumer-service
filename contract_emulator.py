"""Local stand-in for the PaymentsCo API.

Requests made by the billing modules are routed here instead of the network. Each request is
validated against the active OpenAPI contract (so a v2 spec really does reject v1-style calls)
and, if valid, applied to a small in-memory store so the demo app behaves like a real service.
"""

from __future__ import annotations

import os
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import requests
import yaml

_VENDOR_DIR = Path(__file__).resolve().parent.parent / "paymentsco-apivendor"
DEFAULT_SPEC_PATH = _VENDOR_DIR / "openapi.yaml"
SPEC_FILES = {"v1": _VENDOR_DIR / "specs" / "v1.yaml", "v2": _VENDOR_DIR / "specs" / "v2.yaml"}

_LOCK = threading.Lock()
_PAYMENTS: list[dict[str, Any]] = []
_TRANSFERS: list[dict[str, Any]] = []


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:14]}"


def _seed_payments() -> None:
    now = datetime.now(UTC)
    for amount, minutes_ago in ((12900, 190), (4999, 95), (8700, 41), (2500, 7)):
        _PAYMENTS.append(
            {
                "id": _new_id("ch"),
                "amount": amount,
                "currency": "usd",
                "status": "succeeded",
                "created": (now - timedelta(minutes=minutes_ago)).isoformat(),
            }
        )


_seed_payments()


class ContractResponse:
    """Minimal response object compatible with the parts of requests/httpx the app uses."""

    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict[str, Any]:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"{self.status_code} {self._payload.get('error', 'Request failed')}")


def load_active_spec(spec_mode: str = "auto") -> tuple[dict[str, Any], str]:
    """Read the OpenAPI contract from disk on every call so spec changes apply immediately."""
    if spec_mode in SPEC_FILES:
        candidate = SPEC_FILES[spec_mode]
    else:
        env_path = os.environ.get("PAYMENTSCO_SPEC_PATH", "").strip()
        candidate = Path(env_path) if env_path else DEFAULT_SPEC_PATH
    data = yaml.safe_load(candidate.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"Invalid OpenAPI document at {candidate}")
    return data, str(candidate)


def get_spec_version(spec: dict[str, Any]) -> str:
    info = spec.get("info")
    return str(info.get("version") or "unknown") if isinstance(info, dict) else "unknown"


def _contract_error(
    method: str,
    url: str,
    params: dict[str, Any] | None,
    json_body: dict[str, Any] | None,
    spec: dict[str, Any],
) -> tuple[int, dict[str, Any]] | None:
    version = get_spec_version(spec)
    path = urlsplit(url).path or "/"
    paths = spec.get("paths") or {}
    path_item = paths.get(path)
    verb = method.lower()

    if not isinstance(path_item, dict) or verb not in path_item:
        err: dict[str, Any] = {
            "error": f"Endpoint {method.upper()} {path} not found in PaymentsCo API v{version}",
        }
        if verb == "delete" and path == "/v1/charges" and "/v2/charges" in paths:
            err["hint"] = "Replacement available: DELETE /v2/charges"
        return 404, err

    operation = path_item[verb] or {}

    if params:
        declared = {
            str(p.get("name"))
            for p in (operation.get("parameters") or [])
            if isinstance(p, dict) and p.get("name")
        }
        unknown = [k for k in params if k not in declared]
        if unknown:
            names = ", ".join(repr(k) for k in unknown)
            return 400, {"error": f"Unsupported query parameter {names} in PaymentsCo API v{version}"}

    schema = (
        ((operation.get("requestBody") or {}).get("content") or {})
        .get("application/json", {})
        .get("schema", {})
    )
    required = [str(f) for f in (schema.get("required") or [])]
    missing = [f for f in required if f not in (json_body or {})]
    if missing:
        return 422, {"error": f"Missing required request body field(s): {', '.join(missing)}"}

    return None


def _apply(
    method: str,
    path: str,
    params: dict[str, Any] | None,
    json_body: dict[str, Any] | None,
) -> tuple[int, dict[str, Any]]:
    params = params or {}
    body = json_body or {}
    now = datetime.now(UTC).isoformat()

    if method == "POST" and path == "/v1/payments":
        payment = {
            "id": _new_id("ch"),
            "amount": int(body.get("amount", 0)),
            "currency": str(body.get("currency", "usd")).lower(),
            "status": "succeeded",
            "created": now,
        }
        with _LOCK:
            _PAYMENTS.append(payment)
        return 201, dict(payment)

    if method == "GET" and path == "/v1/payments":
        currency = params.get("currency")
        limit = int(params.get("limit", 10))
        with _LOCK:
            rows = sorted(_PAYMENTS, key=lambda p: p["created"], reverse=True)
            if currency:
                rows = [p for p in rows if p["currency"] == str(currency).lower()]
            return 200, {"object": "list", "data": [dict(p) for p in rows[:limit]]}

    if method == "DELETE" and path in ("/v1/charges", "/v2/charges"):
        charge_id = body.get("id")
        with _LOCK:
            for payment in _PAYMENTS:
                if payment["id"] == charge_id:
                    payment["status"] = "cancelled"
                    return 200, dict(payment)
        return 404, {"error": f"No such charge: {charge_id}"}

    if method == "POST" and path == "/v1/transfers":
        transfer = {
            "id": _new_id("tr"),
            "amount": int(body.get("amount", 0)),
            "account_id": body.get("account_id"),
            "destination_country": body.get("destination_country"),
            "status": "pending",
            "created": now,
        }
        with _LOCK:
            _TRANSFERS.append(transfer)
        return 201, dict(transfer)

    return (201 if method == "POST" else 200), {"ok": True}


def handle_request(
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None,
    json_body: dict[str, Any] | None,
    spec: dict[str, Any],
) -> tuple[int, dict[str, Any]]:
    error = _contract_error(method, url, params, json_body, spec)
    if error is not None:
        return error
    return _apply(method.upper(), urlsplit(url).path or "/", params, json_body)


@contextmanager
def emulate_paymentsco_api(spec_mode: str = "auto") -> Iterator[dict[str, Any]]:
    """Route requests/httpx calls to the local PaymentsCo stand-in for the duration of the block."""
    spec, source = load_active_spec(spec_mode)

    originals = (requests.delete, requests.post, httpx.get)

    def _dispatch(method: str, url: str, **kwargs: Any) -> ContractResponse:
        params = kwargs.get("params")
        body = kwargs.get("json")
        status, payload = handle_request(
            method,
            url,
            params=params if isinstance(params, dict) else None,
            json_body=body if isinstance(body, dict) else None,
            spec=spec,
        )
        return ContractResponse(status, payload)

    requests.delete = lambda url, **kw: _dispatch("DELETE", url, **kw)  # type: ignore[assignment]
    requests.post = lambda url, **kw: _dispatch("POST", url, **kw)  # type: ignore[assignment]
    httpx.get = lambda url, **kw: _dispatch("GET", url, **kw)  # type: ignore[assignment]

    try:
        yield {"version": get_spec_version(spec), "source": source}
    finally:
        requests.delete, requests.post, httpx.get = originals
