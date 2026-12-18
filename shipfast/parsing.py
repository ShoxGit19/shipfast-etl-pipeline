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

