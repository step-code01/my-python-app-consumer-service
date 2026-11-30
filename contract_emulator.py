"""In-process OpenAPI contract validator for live before/after visual demos."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import requests
import yaml

DEFAULT_SPEC_PATH = Path(__file__).resolve().parent.parent / "paymentsco-apivendor" / "openapi.yaml"
DEFAULT_V1_SPEC_PATH = (
    Path(__file__).resolve().parent.parent / "paymentsco-apivendor" / "specs" / "v1.yaml"
)
DEFAULT_V2_SPEC_PATH = (
    Path(__file__).resolve().parent.parent / "paymentsco-apivendor" / "specs" / "v2.yaml"
)

_FALLBACK_V1_SPEC: dict[str, Any] = {
    "openapi": "3.1.0",
    "info": {"title": "PaymentsCo API", "version": "1.0.0"},
    "paths": {
        "/v1/charges": {"delete": {}},
        "/v1/payments": {
            "get": {"parameters": [{"name": "currency"}, {"name": "limit"}]},
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {"schema": {"required": ["amount"]}},
                    }
                }
            },
        },
        "/v1/transfers": {
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {"schema": {"required": ["amount", "account_id"]}},
                    }
                }
            }
        },
    },
}

_FALLBACK_V2_SPEC: dict[str, Any] = {
    "openapi": "3.1.0",
    "info": {"title": "PaymentsCo API", "version": "2.0.0"},
    "paths": {
        "/v2/charges": {"delete": {}},
        "/v1/payments": {
            "get": {"parameters": [{"name": "limit"}]},
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {"schema": {"required": ["amount", "currency"]}},
                    }
                }
            },
        },
        "/v1/transfers": {
            "post": {
                "requestBody": {
                    "content": {
                        "application/json": {
                            "schema": {"required": ["amount", "account_id", "destination_country"]}
                        },
                    }
                }
            }
        },
    },
}


class ContractResponse:
    """Minimal HTTP response object compatible with requests and httpx."""

    def __init__(self, status_code: int, payload: dict[str, Any], method: str, url: str) -> None:
        self.status_code = status_code
        self._payload = payload
        self.method = method
        self.url = url

    def json(self) -> dict[str, Any]:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            err_msg = self._payload.get("error", f"HTTP {self.status_code}")
            raise RuntimeError(f"{self.status_code} {err_msg}")


def load_active_spec(spec_mode: str = "auto") -> tuple[dict[str, Any], str]:
    """Load active OpenAPI YAML contract dynamically from disk or fallback snapshot."""
    if spec_mode == "v1":
        if DEFAULT_V1_SPEC_PATH.is_file():
            data = yaml.safe_load(DEFAULT_V1_SPEC_PATH.read_text(encoding="utf-8"))
            return data, str(DEFAULT_V1_SPEC_PATH)
        return _FALLBACK_V1_SPEC, "builtin:v1"

    if spec_mode == "v2":
        if DEFAULT_V2_SPEC_PATH.is_file():
            data = yaml.safe_load(DEFAULT_V2_SPEC_PATH.read_text(encoding="utf-8"))
            return data, str(DEFAULT_V2_SPEC_PATH)
        return _FALLBACK_V2_SPEC, "builtin:v2"

    env_path = os.environ.get("PAYMENTSCO_SPEC_PATH", "").strip()
    candidate = Path(env_path) if env_path else DEFAULT_SPEC_PATH
    if candidate.is_file():
        data = yaml.safe_load(candidate.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data, str(candidate)

    return _FALLBACK_V1_SPEC, "builtin:v1"


def get_spec_version(spec: dict[str, Any]) -> str:
    """Extract info.version string from loaded OpenAPI mapping."""
    info = spec.get("info")
    if isinstance(info, dict):
        return str(info.get("version") or "unknown")
    return "unknown"


def validate_request_against_spec(
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    spec: dict[str, Any],
) -> tuple[int, dict[str, Any]]:
    """Validate an HTTP request against the active OpenAPI spec and return (status, payload)."""
    version = get_spec_version(spec)
    path = urlsplit(url).path or "/"
    paths = spec.get("paths") or {}
    path_item = paths.get(path)
    method_lower = method.lower()

    if not isinstance(path_item, dict) or method_lower not in path_item:
        hint = None
        if method_lower == "delete" and path == "/v1/charges" and "/v2/charges" in paths:
            hint = "Replacement available: DELETE /v2/charges"
        err: dict[str, Any] = {
            "error": f"Endpoint {method.upper()} {path} not found in PaymentsCo API v{version}",
            "api_version": version,
        }
        if hint:
            err["hint"] = hint
        return 404, err

    operation = path_item[method_lower] or {}

    if params:
        declared_params = {
            str(p.get("name"))
            for p in (operation.get("parameters") or [])
            if isinstance(p, dict) and p.get("name")
        }
        unknown = [k for k in params if k not in declared_params]
        if unknown:
            return 400, {
                "error": (
                    f"Unsupported query parameter {', '.join(repr(k) for k in unknown)} "
                    f"in PaymentsCo API v{version}"
                ),
                "allowed_query_params": sorted(declared_params),
                "api_version": version,
            }

    req_body = operation.get("requestBody") or {}
    content = req_body.get("content") or {}
    app_json = content.get("application/json") or {}
    schema = app_json.get("schema") or {}
    required_fields = [str(f) for f in (schema.get("required") or [])]

    if required_fields:
        provided = set((json_body or {}).keys())
        missing = [f for f in required_fields if f not in provided]
        if missing:
            return 422, {
                "error": f"Missing required request body field(s): {', '.join(missing)}",
                "required_fields": required_fields,
                "api_version": version,
            }

    success_code = 201 if method_lower == "post" else 200
    return success_code, {
        "ok": True,
        "status": "succeeded",
        "api_version": version,
        "endpoint": f"{method.upper()} {path}",
        "params": params or {},
        "echo": json_body or {},
    }


@contextmanager
def emulate_paymentsco_api(spec_mode: str = "auto") -> Iterator[dict[str, Any]]:
    """Temporarily route requests/httpx calls to the in-process OpenAPI contract validator."""
    spec, source = load_active_spec(spec_mode)

    orig_req_delete = requests.delete
    orig_req_post = requests.post
    orig_httpx_get = httpx.get

    def _dispatch(method: str, url: str, **kwargs: Any) -> ContractResponse:
        params = kwargs.get("params")
        json_body = kwargs.get("json")
        status_code, payload = validate_request_against_spec(
            method,
            url,
            params=params if isinstance(params, dict) else None,
            json_body=json_body if isinstance(json_body, dict) else None,
            spec=spec,
        )
        return ContractResponse(status_code, payload, method, url)

    requests.delete = lambda url, **kwargs: _dispatch("DELETE", url, **kwargs)  # type: ignore[assignment]
    requests.post = lambda url, **kwargs: _dispatch("POST", url, **kwargs)  # type: ignore[assignment]
    httpx.get = lambda url, **kwargs: _dispatch("GET", url, **kwargs)  # type: ignore[assignment]

    try:
        yield {"spec": spec, "version": get_spec_version(spec), "source": source}
    finally:
        requests.delete = orig_req_delete
        requests.post = orig_req_post
        httpx.get = orig_httpx_get
