import datetime as dt
import pytest

from shipfast.parsing import parse_datetime, parse_date


@pytest.mark.parametrize("value, expected", [
    ("2026-11-03 14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("2026-11-03T14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("03.11.2026 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("03.11.2026 14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("11/03/2026 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("11/03/2026 14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T09:22:05Z", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T12:22:05+03:00", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T14:22:05+05:00", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T09:22:05+00:00", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T23:30:00Z", dt.datetime(2026, 11, 4, 4, 30)),
    ("2026-12-31T23:59:59Z", dt.datetime(2027, 1, 1, 4, 59, 59)),
    ("2024-02-29 12:00", dt.datetime(2024, 2, 29, 12, 0)),
    ("  2026-11-03 14:22  ", dt.datetime(2026, 11, 3, 14, 22)),
    ("1795879181", dt.datetime(2026, 11, 28, 20, 19, 41)),
    (1795879181, dt.datetime(2026, 11, 28, 20, 19, 41)),
])
def test_valid_datetime(value, expected):
    result = parse_datetime(value)

    assert isinstance(result, dt.datetime)
    assert result == expected
    assert result.tzinfo is None


@pytest.mark.parametrize("value", [
    None,
    "",
    "   ",
    "\t",
])
def test_empty_datetime(value):
    assert parse_datetime(value) is None


@pytest.mark.parametrize("value", [
    "ABC",
    "2026-11-03",
    "31.11.2026 12:00",
    "2026-02-29 12:00",
    "2026-13-01 12:00",
    "2026-11-03 25:00",
    "2026-11-03 12:60",
    "2026-11-03 12:00:60",
    "2026/11/03 12:00",
    "12345",
    "1795879181000",
    "N/A",
    "null",
    True,
    [],
    {},
])
def test_invalid_datetime(value):
    with pytest.raises(ValueError):
        parse_datetime(value)


@pytest.mark.parametrize("value, expected", [
    ("2026-11-03", dt.date(2026, 11, 3)),
    ("03.11.2026", dt.date(2026, 11, 3)),
    ("11/03/2026", dt.date(2026, 11, 3)),
    ("2024-02-29", dt.date(2024, 2, 29)),
    ("31.12.2026", dt.date(2026, 12, 31)),
    ("12/31/2026", dt.date(2026, 12, 31)),
    ("  2026-11-03  ", dt.date(2026, 11, 3)),
])
def test_valid_date(value, expected):
    result = parse_date(value)

    assert type(result) is dt.date
    assert result == expected


@pytest.mark.parametrize("value", [
    None,
    "",
    "   ",
])
def test_empty_date(value):
    assert parse_date(value) is None


@pytest.mark.parametrize("value", [
    "ABC",
    "2026-02-29",
    "31.11.2026",
    "2026-13-01",
    "2026-11-31",
    "2026/11/03",
    "2026-11-03 14:22:05",
    "13/25/2026",
    "N/A",
    "null",
    "1795879181",
    True,
])
def test_invalid_date(value):
    with pytest.raises(ValueError):
        parse_date(value)