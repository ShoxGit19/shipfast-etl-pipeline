"""T7: client for the ShipFast partner API (mock_api/server.py)."""
from __future__ import annotations

import datetime as dt
import math
import time

import requests


class ApiError(Exception):
    """API failure with the last HTTP status, or None for a network failure."""

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:
    def __init__(
        self, base_url, api_key, timeout=2.0, max_retries=4,
        backoff=0.5, sleep=time.sleep,
    ):
        """Configure bounded retries and an injectable sleep function."""
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self._rates_cache: dict[dt.date, dict] = {}
        self._published_rates: dict[dt.date, dict] = {}

    def get_json(self, path, params=None):
        """GET base_url + path with retries. Returns the parsed JSON body."""
        url = self.base_url + "/" + path.lstrip("/")
        retry_statuses = {429, 500, 502, 503, 504}
        for attempt in range(self.max_retries + 1):
            status = None
            retry_after = None
            try:
                response = requests.get(
                    url,
                    params=params,
                    headers={"X-API-Key": self.api_key},
                    timeout=self.timeout,
                )
                status = response.status_code
                if status == 200:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise ApiError(status, "Invalid JSON response") from exc
                if status not in retry_statuses:
                    raise ApiError(status)
                retry_after = response.headers.get("Retry-After")
            except (requests.Timeout, requests.ConnectionError):
                status = None

            if attempt == self.max_retries:
                raise ApiError(status, "Retry limit exhausted")
            delay = self.backoff * 2**attempt
            if retry_after is not None:
                try:
                    seconds = float(retry_after)
                    if math.isfinite(seconds) and seconds >= 0:
                        delay = seconds
                except (ValueError, TypeError):
                    pass
            self.sleep(delay)
        raise ApiError(None, "Invalid retry configuration")

    def get_rates(self, day: dt.date) -> dict:
        """Return cached rates, falling back at most seven calendar days."""
        if day in self._rates_cache:
            return self._rates_cache[day]
        for days_back in range(8):
            try:
                candidate = day - dt.timedelta(days=days_back)
            except OverflowError:
                break
            # A cached fallback is not evidence that rates were published on
            # that candidate day: reusing it could exceed the 7-day boundary.
            if candidate in self._published_rates:
                rates = self._published_rates[candidate]
            else:
                try:
                    body = self.get_json("/rates", params={"date": candidate.isoformat()})
                except ApiError as exc:
                    if exc.status == 404:
                        continue
                    raise
                rates = body["rates"]
                self._published_rates[candidate] = rates
            self._rates_cache[day] = rates
            return rates
        raise ApiError(404, "No exchange rates within the previous 7 days")

    def get_rate(self, day: dt.date, currency: str) -> float:
        """Units of `currency` per 1 USD on `day`. USD is always 1.0 (no request)."""
        currency = currency.strip().upper()
        if currency == "USD":
            return 1.0
        return float(self.get_rates(day)[currency])

    def get_all_customers(self) -> list:
        """Every customer, following next_page until it is null."""
        customers = []
        page = 1
        seen_pages = set()
        while page is not None:
            if page in seen_pages:
                raise ApiError(None, "Pagination returned a repeated page")
            seen_pages.add(page)
            body = self.get_json("/customers", params={"page": page})
            customers.extend(body["items"])
            page = body["next_page"]
        return customers
