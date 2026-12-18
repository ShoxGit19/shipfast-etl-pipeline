import pytest

from shipfast.parsing import parse_weight, normalize_phone


@pytest.mark.parametrize("value, expected", [
    ("1.5", 1.5),
    ("1,5", 1.5),
    ("2.25 kg", 2.25),
    ("1500g", 1.5),
    ("1500 g", 1.5),
    ("750 G", 0.75),
    ("0.7KG", 0.7),
    ("125g", 0.125),
    ("1000g", 1.0),
    ("1g", 0.001),
    ("2500 G", 2.5),
    ("  2.5 kg  ", 2.5),
    ("1.23456", 1.235),
    ("2,56789 kg", 2.568),
    ("0", 0.0),
    ("0 kg", 0.0),
    ("11361g", 11.361),
    ("331g", 0.331),
    ("3,81", 3.81),
    ("287.647", 287.647),
])
def test_valid_weight(value, expected):
    result = parse_weight(value)

    assert isinstance(result, float)
    assert result == pytest.approx(expected)


@pytest.mark.parametrize("value", [
    None,
    "",
    "   ",
    "\t",
])
def test_empty_weight(value):
    assert parse_weight(value) is None


@pytest.mark.parametrize("value", [
    "ABC",
    "12 lb",
    "12kgkg",
    "1.2.3",
    "1,2,3",
    "kg",
    "g",
    "12 tons",
    "NaN",
    "Infinity",
    "1e3",
    "--15",
    True,
    [],
    {},
])
def test_invalid_weight(value):
    with pytest.raises(ValueError):
        parse_weight(value)


@pytest.mark.parametrize("value, expected", [
    ("+998 90 123 45 67", "+998901234567"),
    ("90-123-45-67", "+998901234567"),
    ("998901234567", "+998901234567"),
    ("901234567", "+998901234567"),
    ("8901234567", "+998901234567"),
    ("8 90 123 45 67", "+998901234567"),
    ("(90) 123-45-67", "+998901234567"),
    ("+998(90)1234567", "+998901234567"),
    ("  901234567  ", "+998901234567"),
    ("+998 88 942 25 54", "+998889422554"),
    ("(93) 883 1834", "+998938831834"),
    ("998904086339", "+998904086339"),
    ("+998331410644", "+998331410644"),
])
def test_valid_phone(value, expected):
    result = normalize_phone(value)

    assert isinstance(result, str)
    assert result == expected
    assert result.startswith("+998")
    assert len(result) == 13


@pytest.mark.parametrize("value", [
    None,
    "",
    "   ",
    "N/A",
    "ABC",
    "12345",
    "12345678",
    "1234567890",
    "12345678901",
    "123456789012",
    "+79991234567",
    "+998",
    "---",
])
def test_invalid_phone(value):
    assert normalize_phone(value) is None