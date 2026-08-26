import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AccountingClient:
    def __init__(self, base_url, api_key="demo-key-1234", timeout=10):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def request(self, method, path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.base_url + path, data=body, method=method, headers={"X-API-Key": self.api_key, "Content-Type": "application/json"})
        for attempt in range(3):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return response.status, json.loads(response.read())
            except HTTPError as error:
                return error.code, json.loads(error.read())
            except URLError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)

    def get_partners(self):
        return self.request("GET", "/partners")[1]["data"]["partners"]

    def get_tax_codes(self):
        return self.request("GET", "/tax-codes")[1]["data"]["tax_codes"]

    def get_invoices(self):
        return self.request("GET", "/invoices")[1]["data"]["invoices"]

    def post_invoice(self, payload):
        data = payload.as_dict() if hasattr(payload, "as_dict") else payload
        return self.request("POST", "/invoices", data)

    def delete_invoices(self):
        return self.request("DELETE", "/invoices")

    partners = get_partners
    tax_codes = get_tax_codes
    invoices = get_invoices
    create_invoice = post_invoice
