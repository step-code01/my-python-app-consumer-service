"""Visual demo web UI for My Python App Consumer Service."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

import billing.charges
import billing.checkout
import billing.payments
import billing.transfers
from contract_emulator import emulate_paymentsco_api, get_spec_version, load_active_spec

app = FastAPI(title="Acme Billing App (PaymentsCo Consumer)", version="1.0.0")


ActionSpec = tuple[str, str, str, str, Callable[[], dict[str, Any]]]


def _get_actions() -> dict[str, tuple[str, str, str, Callable[[], dict[str, Any]]]]:
    importlib.reload(billing.checkout)
    importlib.reload(billing.payments)
    importlib.reload(billing.charges)
    importlib.reload(billing.transfers)

    return {
        "create_payment": (
            "Create Payment",
            "POST /v1/payments",
            "billing/checkout.py",
            lambda: billing.checkout.create_payment(amount=2500),
        ),
        "list_payments": (
            "List Payments",
            "GET /v1/payments",
            "billing/payments.py",
            lambda: billing.payments.list_payments(limit=5),
        ),
        "cancel_charge": (
            "Cancel Charge",
            "DELETE /v1/charges",
            "billing/charges.py",
            lambda: billing.charges.cancel_charge(charge_id="ch_demo_001"),
        ),
        "initiate_transfer": (
            "Initiate Transfer",
            "POST /v1/transfers",
            "billing/transfers.py",
            lambda: billing.transfers.initiate_transfer(amount=10000, account_id="acct_demo_01"),
        ),
    }


def _execute_action(action_id: str, spec_mode: str) -> dict[str, Any]:
    actions = _get_actions()
    if action_id not in actions:
        raise HTTPException(status_code=404, detail=f"Unknown action: {action_id}")

    title, endpoint, file_path, fn = actions[action_id]
    with emulate_paymentsco_api(spec_mode=spec_mode) as ctx:
        try:
            payload = fn()
            status_code = 201 if endpoint.startswith("POST") else 200
            return {
                "id": action_id,
                "title": title,
                "endpoint": endpoint,
                "file": file_path,
                "ok": True,
                "status_code": status_code,
                "spec_version": ctx["version"],
                "data": payload,
                "error": None,
            }
        except RuntimeError as exc:
            msg = str(exc)
            code = 500
            for candidate in (400, 404, 422):
                if msg.startswith(f"{candidate} "):
                    code = candidate
                    msg = msg[len(f"{candidate} ") :]
                    break
            return {
                "id": action_id,
                "title": title,
                "endpoint": endpoint,
                "file": file_path,
                "ok": False,
                "status_code": code,
                "spec_version": ctx["version"],
                "data": None,
                "error": msg,
            }


@app.get("/api/status")
def get_status(spec_mode: str = Query("auto")) -> dict[str, Any]:
    spec, source = load_active_spec(spec_mode=spec_mode)
    return {
        "service": "my-python-app-consumer-service",
        "spec_version": get_spec_version(spec),
        "spec_source": source,
        "spec_mode": spec_mode,
    }


@app.post("/api/run/all")
def run_all_actions(spec_mode: str = Query("auto")) -> dict[str, Any]:
    spec, source = load_active_spec(spec_mode=spec_mode)
    version = get_spec_version(spec)
    results = [_execute_action(aid, spec_mode) for aid in _get_actions()]
    passed = sum(1 for r in results if r["ok"])
    return {
        "spec_version": version,
        "spec_source": source,
        "passed": passed,
        "total": len(results),
        "results": results,
    }


@app.post("/api/run/{action_id}")
def run_single_action(action_id: str, spec_mode: str = Query("auto")) -> dict[str, Any]:
    return _execute_action(action_id, spec_mode)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _HTML_PAGE


_HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Acme Billing App · PaymentsCo Consumer Demo</title>
  <style>
    :root {
      --bg: #0b0d12;
      --card: #131722;
      --raise: #191e2c;
      --line: rgba(255, 255, 255, 0.09);
      --text: #eef1f6;
      --muted: #9aa3b2;
      --ok: #34d399;
      --ok-bg: rgba(52, 211, 153, 0.12);
      --bad: #f87171;
      --bad-bg: rgba(248, 113, 113, 0.12);
      --accent: #e0523c;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 32px 24px 56px;
    }
    .wrap { max-width: 1020px; margin: 0 auto; }
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 22px;
    }
    h1 { margin: 0 0 4px; font-size: 24px; font-weight: 650; letter-spacing: -0.02em; }
    .sub { margin: 0; color: var(--muted); font-size: 13.5px; }
    .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 600;
      border: 1px solid var(--line);
      background: var(--card);
    }
    .pill.v1 { color: var(--ok); border-color: rgba(52, 211, 153, 0.35); background: var(--ok-bg); }
    .pill.v2 { color: var(--bad); border-color: rgba(248, 113, 113, 0.35); background: var(--bad-bg); }
    select, button {
      font: inherit;
      border-radius: 8px;
      border: 1px solid var(--line);
      background: var(--card);
      color: var(--text);
      padding: 8px 13px;
      font-size: 13px;
      cursor: pointer;
    }
    button.primary {
      background: var(--accent);
      border-color: var(--accent);
      color: #fff;
      font-weight: 600;
    }
    button:hover { filter: brightness(1.1); }
    .summary {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      padding: 14px 18px;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: var(--card);
      margin-bottom: 20px;
      font-size: 13.5px;
    }
    .summary strong { font-size: 15px; }
    .summary.ok { border-color: rgba(52, 211, 153, 0.35); }
    .summary.bad { border-color: rgba(248, 113, 113, 0.35); }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(440px, 1fr));
      gap: 16px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 18px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .card.pass { border-color: rgba(52, 211, 153, 0.4); }
    .card.fail { border-color: rgba(248, 113, 113, 0.45); }
    .cardHead {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
    }
    .cardTitle { margin: 0 0 4px; font-size: 16px; font-weight: 600; }
    .meta { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: var(--muted); }
    .badge {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      font-weight: 650;
      padding: 3px 9px;
      border-radius: 999px;
      white-space: nowrap;
      border: 1px solid var(--line);
      color: var(--muted);
    }
    .badge.pass { color: var(--ok); background: var(--ok-bg); border-color: rgba(52, 211, 153, 0.35); }
    .badge.fail { color: var(--bad); background: var(--bad-bg); border-color: rgba(248, 113, 113, 0.35); }
    pre {
      margin: 0;
      padding: 12px;
      border-radius: 8px;
      background: #080a0f;
      border: 1px solid var(--line);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      line-height: 1.45;
      overflow-x: auto;
      color: #d6dde8;
      min-height: 76px;
    }
    .card.fail pre { color: #fca5a5; }
    .cardActions { display: flex; justify-content: flex-end; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div>
        <h1>Acme Billing App</h1>
        <p class="sub">Python consumer service calling <code>https://api.paymentsco.com</code></p>
      </div>
      <div class="controls">
        <span id="spec-pill" class="pill">Spec: loading…</span>
        <select id="spec-mode" aria-label="Contract mode" onchange="runAll()">
          <option value="auto">Auto (live paymentsco-apivendor)</option>
          <option value="v1">Force v1.0.0</option>
          <option value="v2">Force v2.0.0</option>
        </select>
        <button class="primary" type="button" onclick="runAll()">Run All Checks</button>
      </div>
    </div>

    <div id="summary" class="summary">
      <strong id="summary-title">Running live billing checks…</strong>
      <span id="summary-meta" class="meta"></span>
    </div>

    <div id="cards" class="grid"></div>
  </div>

  <script>
    const cardsEl = document.getElementById('cards');
    const summaryEl = document.getElementById('summary');
    const summaryTitleEl = document.getElementById('summary-title');
    const summaryMetaEl = document.getElementById('summary-meta');
    const specPillEl = document.getElementById('spec-pill');
    const specModeEl = document.getElementById('spec-mode');

    function renderResults(payload) {
      const ver = payload.spec_version || 'unknown';
      specPillEl.textContent = `PaymentsCo Spec: v${ver}`;
      specPillEl.className = 'pill ' + (ver.startsWith('2') ? 'v2' : 'v1');

      const allPass = payload.passed === payload.total;
      summaryEl.className = 'summary ' + (allPass ? 'ok' : 'bad');
      summaryTitleEl.textContent = allPass
        ? `All systems operational (${payload.passed}/${payload.total} endpoints healthy)`
        : `Service degraded (${payload.passed}/${payload.total} endpoints healthy)`;
      summaryMetaEl.textContent = payload.spec_source || '';

      cardsEl.innerHTML = payload.results.map((r) => {
        const cls = r.ok ? 'pass' : 'fail';
        const badge = r.ok ? `PASS ${r.status_code}` : `FAIL ${r.status_code}`;
        const body = r.ok
          ? JSON.stringify(r.data, null, 2)
          : `Error (${r.status_code}): ${r.error}`;
        return `
          <section class="card ${cls}" id="card-${r.id}">
            <div class="cardHead">
              <div>
                <h2 class="cardTitle">${r.title}</h2>
                <div class="meta">${r.endpoint} · ${r.file}</div>
              </div>
              <span class="badge ${cls}">${badge}</span>
            </div>
            <pre>${escapeHtml(body)}</pre>
            <div class="cardActions">
              <button type="button" onclick="runOne('${r.id}')">Re-run ${r.title}</button>
            </div>
          </section>
        `;
      }).join('');
    }

    function escapeHtml(text) {
      return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    async function runAll() {
      const mode = specModeEl.value;
      const res = await fetch(`/api/run/all?spec_mode=${encodeURIComponent(mode)}`, { method: 'POST' });
      const data = await res.json();
      renderResults(data);
    }

    async function runOne(id) {
      await runAll();
    }

    runAll();
  </script>
</body>
</html>
"""
