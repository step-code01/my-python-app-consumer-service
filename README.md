# My Python App Consumer Service

Python consumer service calling the PaymentsCo API (`https://api.paymentsco.com`), used for end-to-end APISync breaking change detection and remediation PR testing.

## Modules

- `billing/charges.py`: Cancels charges (`DELETE /v1/charges`)
- `billing/payments.py`: Lists payments (`GET /v1/payments`)
- `billing/checkout.py`: Creates payments (`POST /v1/payments`)
- `billing/transfers.py`: Initiates transfers (`POST /v1/transfers`)
