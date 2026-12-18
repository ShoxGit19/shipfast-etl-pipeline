import datetime as dt
from unittest.mock import Mock

import pytest
import requests

from shipfast.api import ApiClient, ApiError


def response(status=200, body=None, headers=None):
    return Mock(status_code=status, headers=headers or {}, json=Mock(return_value=body))


def test_request_contract_and_json(monkeypatch):
    request = Mock(return_value=response(body={"ok": True}))
    monkeypatch.setattr("shipfast.api.requests.get", request)
    client = ApiClient("http://partner.test/", "different-key", timeout=7)
    assert client.get_json("/customers", {"page": 4}) == {"ok": True}
    request.assert_called_once_with(
        "http://partner.test/customers", params={"page": 4},
        headers={"X-API-Key": "different-key"}, timeout=7,
    )


@pytest.mark.parametrize("failure", [429, 500, 502, 503, 504,
                                      requests.Timeout(), requests.ConnectionError()])
def test_retry_limit_and_backoff(monkeypatch, failure):
    effect = failure if isinstance(failure, Exception) else response(failure)
    request = Mock(side_effect=[effect] * 5)
    monkeypatch.setattr("shipfast.api.requests.get", request)
    sleeps = []
    client = ApiClient("http://partner", "key", sleep=sleeps.append)
    with pytest.raises(ApiError) as error:
        client.get_json("/rates")
    assert error.value.status == (None if isinstance(failure, Exception) else failure)
    assert request.call_count == 5
    assert sleeps == [0.5, 1.0, 2.0, 4.0]


@pytest.mark.parametrize("status", [400, 401, 403, 404, 418])
def test_nonretry_status(monkeypatch, status):
    request = Mock(return_value=response(status))
    monkeypatch.setattr("shipfast.api.requests.get", request)
    sleeps = []
    with pytest.raises(ApiError) as error:
        ApiClient("http://partner", "key", sleep=sleeps.append).get_json("/x")
    assert error.value.status == status
    assert request.call_count == 1 and sleeps == []


def test_retry_after_and_recovery(monkeypatch):
    request = Mock(side_effect=[response(429, headers={"Retry-After": "1.25"}),
                                response(503), response(body={"ok": 1})])
    monkeypatch.setattr("shipfast.api.requests.get", request)
    sleeps = []
    assert ApiClient("http://partner", "key", sleep=sleeps.append).get_json("/x") == {"ok": 1}
    assert sleeps == [1.25, 1.0]


@pytest.mark.parametrize("failures,expected_status", [
    ([response(500), requests.Timeout()], None),
    ([requests.ConnectionError(), response(503)], 503),
])
def test_last_attempt_status(monkeypatch, failures, expected_status):
    monkeypatch.setattr("shipfast.api.requests.get", Mock(side_effect=failures))
    with pytest.raises(ApiError) as error:
        ApiClient("http://partner", "key", max_retries=1, sleep=lambda _: None).get_json("/x")
    assert error.value.status == expected_status


def test_zero_retries(monkeypatch):
    request = Mock(return_value=response(503))
    monkeypatch.setattr("shipfast.api.requests.get", request)
    sleeps = []
    with pytest.raises(ApiError):
        ApiClient("http://partner", "key", max_retries=0, sleep=sleeps.append).get_json("/x")
    assert request.call_count == 1 and not sleeps


def test_usd_never_requests(monkeypatch):
    request = Mock(side_effect=AssertionError("USD must not request rates"))
    monkeypatch.setattr("shipfast.api.requests.get", request)
    assert ApiClient("http://partner", "key").get_rate(dt.date(2026, 1, 1), "USD") == 1.0


@pytest.mark.parametrize("days_back", [0, 1, 7])
def test_rate_fallback_and_cache(days_back):
    client = ApiClient("http://partner", "key")
    rates = {"UZS": 12345.0}
    client.get_json = Mock(side_effect=[ApiError(404)] * days_back + [{"rates": rates}])
    day = dt.date(2026, 11, 10)
    assert client.get_rates(day) == rates
    assert client.get_rates(day) == rates
    assert client.get_rate(day, "UZS") == 12345.0
    assert client.get_json.call_count == days_back + 1
    requested = [call.kwargs["params"]["date"] for call in client.get_json.call_args_list]
    assert requested == [(day - dt.timedelta(days=n)).isoformat() for n in range(days_back + 1)]


def test_rate_fallback_stops_at_seven_previous_days():
    client = ApiClient("http://partner", "key")
    client.get_json = Mock(side_effect=ApiError(404))
    with pytest.raises(ApiError) as error:
        client.get_rates(dt.date(2026, 11, 10))
    assert error.value.status == 404 and client.get_json.call_count == 8


def test_rate_fallback_at_minimum_date():
    client = ApiClient("http://partner", "key")
    client.get_json = Mock(side_effect=ApiError(404))
    with pytest.raises(ApiError) as error:
        client.get_rates(dt.date.min)
    assert error.value.status == 404 and client.get_json.call_count == 1


def test_rate_non404_does_not_fallback():
    client = ApiClient("http://partner", "key")
    client.get_json = Mock(side_effect=ApiError(503))
    with pytest.raises(ApiError) as error:
        client.get_rates(dt.date(2026, 11, 10))
    assert error.value.status == 503 and client.get_json.call_count == 1


def test_cached_fallback_does_not_extend_seven_day_window():
    client = ApiClient("http://partner", "key")
    day = dt.date(2026, 11, 10)
    client.get_json = Mock(side_effect=[ApiError(404)] * 7 + [{"rates": {"UZS": 10}}])
    assert client.get_rates(day) == {"UZS": 10}
    client.get_json = Mock(side_effect=ApiError(404))
    with pytest.raises(ApiError):
        client.get_rates(day + dt.timedelta(days=7))
    assert client.get_json.call_count == 8


def test_pagination_follows_next_page():
    client = ApiClient("http://partner", "key")
    client.get_json = Mock(side_effect=[{"items": [{"id": 1}], "next_page": 8},
                                      {"items": [{"id": 2}], "next_page": None}])
    assert client.get_all_customers() == [{"id": 1}, {"id": 2}]
    assert [c.kwargs["params"] for c in client.get_json.call_args_list] == [{"page": 1}, {"page": 8}]


def test_repeated_next_page_fails_instead_of_looping():
    client = ApiClient("http://partner", "key")
    client.get_json = Mock(return_value={"items": [], "next_page": 1})
    with pytest.raises(ApiError, match="repeated page"):
        client.get_all_customers()
    assert client.get_json.call_count == 1
