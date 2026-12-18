import datetime as dt
from decimal import Decimal

import pytest

from shipfast.parsing import parse_amount, parse_datetime, parse_weight


@pytest.mark.parametrize("seconds", [100000000, 40000000000, 99999999999])
def test_epoch_platform_independent(seconds):
    expected = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=seconds, hours=5)
    assert parse_datetime(str(seconds)) == expected


@pytest.mark.parametrize("unit", ["kg", "g"])
def test_weight_overflow_rejected(unit):
    with pytest.raises(ValueError):
        parse_weight("9" * 400 + unit)


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity"),
                                    Decimal("1.001"), Decimal("1.230")])
def test_decimal_invalid(value):
    with pytest.raises(ValueError):
        parse_amount(value)


def test_large_amount_and_negative_weight():
    amount = parse_amount("9" * 100)
    assert amount == Decimal("9" * 100) and amount.as_tuple().exponent == -2
    assert parse_weight("-1500g") == -1.5


@pytest.mark.parametrize("offset", ["+03:60", "-03:99", "+24:00"])
def test_invalid_offsets_on_all_python_versions(offset):
    with pytest.raises(ValueError):
        parse_datetime("2026-11-03T12:00:00" + offset)
