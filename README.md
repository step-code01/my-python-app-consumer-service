# My Python App Consumer Service

Acme Billing, a small payments app built on the PaymentsCo API (`https://api.paymentsco.com`). It is the consumer repo used to demo APISync catching upstream breaking changes and opening fix PRs.

## Layout

- `billing/charges.py`: cancel a charge (`DELETE /v1/charges`)
- `billing/payments.py`: list payments (`GET /v1/payments`)
- `billing/checkout.py`: create a payment (`POST /v1/payments`)
- `billing/transfers.py`: send a transfer (`POST /v1/transfers`)
- `web.py` + `static/`: the app UI (Payments and Transfers pages)
- `contract_emulator.py`: local stand-in for the PaymentsCo API, validated against the OpenAPI spec

## Run

```bash
../APISync/backend/.venv/bin/uvicorn web:app --reload --port 5050
```

Open `http://localhost:5050`.

The stand-in reads `../paymentsco-apivendor/openapi.yaml` on every request, so running `./demo.sh break` or `./demo.sh reset` in that repo changes the app's behaviour immediately. Add `?spec=v1` or `?spec=v2` to the URL to pin a version instead.
