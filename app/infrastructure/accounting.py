import time
from typing import Any

import httpx

from app.domain.models import APIPayload, RegistrationResult


class AccountingAPIError(RuntimeError):
    def __init__(self, status_code: int, body: dict[str, Any]):
        error = body.get("error") or {}
        super().__init__(error.get("message", f"Accounting API returned HTTP {status_code}"))
        self.status_code = status_code
        self.body = body
        self.code = error.get("code", f"HTTP_{status_code}")


class AccountingHttpClient:
    def __init__(self, base_url: str = "http://localhost:8080", api_key: str = "demo-key-1234", timeout: float = 10.0, max_retries: int = 3):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max(1, max_retries)

    def _request(self, method: str, path: str, **kwargs: Any):
        headers = {"X-API-Key": self.api_key, "Content-Type": "application/json"}
        for attempt in range(self.max_retries):
            try:
                response = httpx.request(method, f"{self.base_url}{path}", headers=headers, timeout=self.timeout, **kwargs)
                body = response.json()
                if response.status_code >= 500 and attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                return response.status_code, body
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt == self.max_retries - 1:
                    raise
                time.sleep(2 ** attempt)
        raise RuntimeError("accounting request exhausted retries")

    @staticmethod
    def _data(response):
        status_code, body = response
        if status_code >= 400:
            raise AccountingAPIError(status_code, body)
        if body.get("success") is not True:
            raise AccountingAPIError(status_code, body)
        return body.get("data") or {}

    def list_partners(self):
        return self._data(self._request("GET", "/partners"))["partners"]

    def list_tax_codes(self):
        return self._data(self._request("GET", "/tax-codes"))["tax_codes"]

    def list_invoices(self):
        return self._data(self._request("GET", "/invoices"))["invoices"]

    def register(self, payload: APIPayload | dict):
        data = payload.as_dict() if hasattr(payload, "as_dict") else payload
        status, body = self._request("POST", "/invoices", json=data)
        return RegistrationResult(status, body)

    def delete_invoices(self):
        return self._request("DELETE", "/invoices")
