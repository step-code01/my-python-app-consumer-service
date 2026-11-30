# My Python App Consumer Service

Python consumer service calling the PaymentsCo API (`https://api.paymentsco.com`), with a lightweight live UI for demonstrating before/after breaking API changes and APISync remediation PRs.

## Modules

- `billing/charges.py`: Cancels charges (`DELETE /v1/charges`)
- `billing/payments.py`: Lists payments (`GET /v1/payments`)
- `billing/checkout.py`: Creates payments (`POST /v1/payments`)
- `billing/transfers.py`: Initiates transfers (`POST /v1/transfers`)
- `web.py`: Visual demo UI validating calls against `../paymentsco-apivendor/openapi.yaml`

## Run the Visual Demo UI

```bash
cd /home/habanera/Documents/Projects/my-python-app-consumer-service
../APISync/backend/.venv/bin/uvicorn web:app --reload --port 5050
```

Open `http://localhost:5050`.
