"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation, localcontext


def parse_amount(value) -> Decimal | None:
    """Parse monetary values into Decimal with exactly two decimal places."""

    if value is None:
        return None

    if isinstance(value, bool):
        raise ValueError("Invalid amount type")

    if isinstance(value, (int, Decimal)):
        amount = Decimal(value)

        if not amount.is_finite():
            raise ValueError("Invalid amount")

        if amount.as_tuple().exponent < -2:
            raise ValueError("Too many decimal places")

    elif isinstance(value, str):
        value = value.strip().lower()

        if value in {"", "-", "n/a", "na", "null", "none"}:
            return None

        value = re.sub(r"\s+", "", value)
        value = re.sub(r"\$|so'm|som|uzs|usd|kzt", "", value)

        negative = value.startswith("-")

        if negative:
            value = value[1:]

        if not re.fullmatch(r"[0-9.,]+", value):
            raise ValueError("Invalid amount format")

        decimal_separator = None
        thousands_separator = None

        if "." in value and "," in value:
            if value.rfind(".") > value.rfind(","):
                decimal_separator = "."
                thousands_separator = ","
            else:
                decimal_separator = ","
                thousands_separator = "."

        elif "." in value or "," in value:
            separator = "." if "." in value else ","

            if value.count(separator) == 1:
                decimal_part = value.split(separator)[1]

                if len(decimal_part) in (1, 2):
                    decimal_separator = separator
                elif len(decimal_part) == 3:
                    thousands_separator = separator
                else:
                    raise ValueError("Invalid decimal places")
            else:
                thousands_separator = separator

        if decimal_separator:
            if value.count(decimal_separator) != 1:
                raise ValueError("Invalid decimal separator")

            integer_part, decimal_part = value.split(decimal_separator)

            if not re.fullmatch(r"[0-9]{1,2}", decimal_part):
                raise ValueError("Invalid decimal part")
        else:
            integer_part = value
            decimal_part = ""

        if thousands_separator:
            groups = integer_part.split(thousands_separator)

            if not re.fullmatch(r"[0-9]{1,3}", groups[0]):
                raise ValueError("Invalid thousands grouping")

            if not all(
                re.fullmatch(r"[0-9]{3}", group)
                for group in groups[1:]
            ):
                raise ValueError("Invalid thousands grouping")

            integer_part = "".join(groups)

        if not re.fullmatch(r"[0-9]+", integer_part):
            raise ValueError("Invalid integer part")

        normalized = integer_part

        if decimal_part:
            normalized += "." + decimal_part

        if negative:
            normalized = "-" + normalized

        try:
            amount = Decimal(normalized)
        except InvalidOperation as exc:
            raise ValueError("Invalid amount") from exc

    else:
        raise ValueError("Invalid amount type")

    try:
        with localcontext() as ctx:
            ctx.prec = max(28, amount.adjusted() + 3)
            return amount.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc

    def parse_datetime(value) -> dt.datetime | None:
        """T2. Parse datetime into Tashkent local time."""
        raise NotImplementedError

    def parse_date(value) -> dt.date | None:
        """T2. Parse date."""
        raise NotImplementedError

    def parse_weight(value) -> float | None:
        """T3. Parse weight into kilograms."""
        raise NotImplementedError

    def normalize_phone(value) -> str | None:
        """T3. Normalize Uzbek phone numbers."""
        raise NotImplementedError

def parse_datetime(value) -> dt.datetime | None:
    """Parse supported timestamps into naive Tashkent local time."""

    if value is None:
        return None

    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("Invalid datetime type")

    value = str(value).strip()

    if not value:
        return None

    tashkent_tz = dt.timezone(dt.timedelta(hours=5))

    if re.fullmatch(r"[0-9]{9,11}", value):
        try:
            timestamp = int(value)

            return dt.datetime.fromtimestamp(
                timestamp,
                tz=tashkent_tz
            ).replace(tzinfo=None)

        except (ValueError, OverflowError, OSError) as exc:
            raise ValueError("Invalid Unix timestamp") from exc

    iso_pattern = (
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
        r"[ T][0-9]{2}:[0-9]{2}"
        r"(?::[0-9]{2})?"
        r"(?:Z|[+-][0-9]{2}:[0-9]{2})?"
    )

    if re.fullmatch(iso_pattern, value):
        try:
            parsed = dt.datetime.fromisoformat(value)

            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(tashkent_tz)

            return parsed.replace(tzinfo=None)

        except (ValueError, OverflowError) as exc:
            raise ValueError("Invalid ISO datetime") from exc

    formats = (
        ("%d.%m.%Y %H:%M:%S", r"[0-9]{2}\.[0-9]{2}\.[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}"),
        ("%d.%m.%Y %H:%M", r"[0-9]{2}\.[0-9]{2}\.[0-9]{4} [0-9]{2}:[0-9]{2}"),
        ("%m/%d/%Y %H:%M:%S", r"[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}"),
        ("%m/%d/%Y %H:%M", r"[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}"),
    )

    for date_format, pattern in formats:
        if re.fullmatch(pattern, value):
            return dt.datetime.strptime(value, date_format)

    raise ValueError(f"Invalid datetime format: {value}")


def parse_date(value) -> dt.date | None:
    """Parse supported date formats into a date object."""

    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError("Invalid date type")

    value = value.strip()

    if not value:
        return None

    formats = (
        ("%Y-%m-%d", r"[0-9]{4}-[0-9]{2}-[0-9]{2}"),
        ("%d.%m.%Y", r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}"),
        ("%m/%d/%Y", r"[0-9]{2}/[0-9]{2}/[0-9]{4}"),
    )

    for date_format, pattern in formats:
        if re.fullmatch(pattern, value):
            return dt.datetime.strptime(value, date_format).date()

    raise ValueError(f"Invalid date format: {value}")


def parse_weight(value) -> float | None:
    """Parse parcel weight into kilograms rounded to three decimals."""

    if value is None:
        return None

    if isinstance(value, bool):
        raise ValueError("Invalid weight type")

    if not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("Invalid weight type")

    value = str(value).strip().lower()

    if not value:
        return None

    pattern = r"(-?[0-9]+(?:[.,][0-9]+)?)\s*(kg|g)?"

    match = re.fullmatch(pattern, value)

    if not match:
        raise ValueError(f"Invalid weight format: {value}")

    number, unit = match.groups()

    weight = float(number.replace(",", "."))

    if unit == "g":
        weight /= 1000

    return round(weight, 3)


def normalize_phone(value) -> str | None:
    """Normalize Uzbek phone numbers into +998XXXXXXXXX format."""

    if value is None:
        return None

    digits = re.sub(r"\D", "", str(value))

    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits

    if len(digits) == 9:
        return "+998" + digits

    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[-9:]

    return None

