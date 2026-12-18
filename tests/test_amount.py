import pytest
from decimal import Decimal

from shipfast.parsing import parse_amount


@pytest.mark.parametrize("value, expected", [
    ("125000", "125000.00"),
    ("125 000", "125000.00"),
    ("1,250.50", "1250.50"),
    ("1.250,50", "1250.50"),
    ("125,000", "125000.00"),
    ("1.250.000", "1250000.00"),
    ("1,250,000", "1250000.00"),
    ("12,5", "12.50"),
    ("12.50", "12.50"),
    ("$12.50", "12.50"),
    ("98 000 so'm", "98000.00"),
    ("150 000 UZS", "150000.00"),
    ("500 USD", "500.00"),
    ("500 KZT", "500.00"),
    ("-1250", "-1250.00"),
    ("-1,250.50", "-1250.50"),
    ("0", "0.00"),
    (0, "0.00"),
    (1250, "1250.00"),
    (Decimal("1250.5"), "1250.50"),
    ("1\u00a0250", "1250.00"),
    ("1\u202f250", "1250.00"),
    ("1\u2009250", "1250.00"),
])
def test_valid_amount(value, expected):
    result = parse_amount(value)

    assert isinstance(result, Decimal)
    assert result == Decimal(expected)
    assert result.as_tuple().exponent == -2


@pytest.mark.parametrize("value", [
    None,
    "",
    "   ",
    "-",
    "N/A",
    "n/a",
    "NA",
    "null",
    "NONE",
    "  Null  ",
])
def test_empty_amount(value):
    assert parse_amount(value) is None


@pytest.mark.parametrize("value", [
    "ABC",
    "12ABC",
    "12,34,567",
    "1.2345",
    "12..50",
    "1,,250",
    "12,3456",
    "12.34.56",
    "--150",
    "12-50",
    "1,250.567",
    "NaN",
    "Infinity",
    True,
    False,
    12.50,
    [],
    {},
])
def test_invalid_amount(value):
    with pytest.raises(ValueError):
        parse_amount(value)