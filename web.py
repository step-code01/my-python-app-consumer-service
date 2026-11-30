"""Acme Billing: a small payments app built on the PaymentsCo API."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import billing.charges
import billing.checkout
import billing.payments
import billing.transfers
from contract_emulator import emulate_paymentsco_api, get_spec_version, load_active_spec

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Acme Billing")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class PaymentIn(BaseModel):
    amount_cents: int = Field(gt=0, le=100_000_000)


class TransferIn(BaseModel):
    amount_cents: int = Field(gt=0, le=100_000_000)
    account_id: str = Field(min_length=3, max_length=64)


def _reload_billing() -> None:
    # Pick up code merged from remediation PRs without restarting the server.
    for module in (billing.charges, billing.checkout, billing.payments, billing.transfers):
        importlib.reload(module)


def _call_vendor(spec_mode: str, fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    _reload_billing()
    with emulate_paymentsco_api(spec_mode) as ctx:
        try:
            result = fn()
        except RuntimeError as exc:
            status, _, message = str(exc).partition(" ")
            raise HTTPException(
                status_code=502,
                detail={
                    "upstream_status": int(status) if status.isdigit() else 500,
                    "message": message or str(exc),
                    "spec_version": ctx["version"],
                },
            ) from exc
    return {**result, "spec_version": ctx["version"]}


@app.get("/api/status")
def status(spec: str = Query("auto")) -> dict[str, str]:
    contract, _ = load_active_spec(spec)
    return {"spec_version": get_spec_version(contract)}


@app.get("/api/payments")
def list_payments(spec: str = Query("auto")) -> dict[str, Any]:
    return _call_vendor(spec, lambda: billing.payments.list_payments(limit=10))


@app.post("/api/payments", status_code=201)
def create_payment(body: PaymentIn, spec: str = Query("auto")) -> dict[str, Any]:
    return _call_vendor(spec, lambda: billing.checkout.create_payment(amount=body.amount_cents))


@app.post("/api/payments/{charge_id}/cancel")
def cancel_payment(charge_id: str, spec: str = Query("auto")) -> dict[str, Any]:
    return _call_vendor(spec, lambda: billing.charges.cancel_charge(charge_id=charge_id))


@app.post("/api/transfers", status_code=201)
def create_transfer(body: TransferIn, spec: str = Query("auto")) -> dict[str, Any]:
    return _call_vendor(
        spec,
        lambda: billing.transfers.initiate_transfer(
            amount=body.amount_cents, account_id=body.account_id
        ),
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
