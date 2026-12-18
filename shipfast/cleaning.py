"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import (
    normalize_phone,
    parse_amount,
    parse_date,
    parse_datetime,
    parse_weight,
)

CLEAN_COLUMNS = [
    "shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city",
    "created_at", "promised_date", "weight_kg", "cost", "currency", "status",
    "updated_at",
]
REJECT_COLUMNS = ["row", "shipment_id", "reason"]
VALID_STATUSES = {"created", "in_transit", "delivered", "cancelled", "lost"}


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_shipments(
    raw: pd.DataFrame, carriers: list[dict], cities: dict,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    # updated_at has a guaranteed, sortable YYYY-MM-DD HH:MM:SS format.
    # A single pass keeps only the newest version without copying raw.
    latest = {}
    rejected = []
    for number, values in enumerate(
        raw[CLEAN_COLUMNS].itertuples(index=False, name=None), start=1
    ):
        record = dict(zip(CLEAN_COLUMNS, values))
        shipment_id = record["shipment_id"].strip()
        record["shipment_id"] = shipment_id
        if not shipment_id:
            rejected.append((number, "", "MISSING_ID"))
            continue
        previous = latest.get(shipment_id)
        if previous is None or record["updated_at"] >= previous[1]["updated_at"]:
            # Iteration order makes the later row win on equal timestamps.
            latest[shipment_id] = (number, record)

    carrier_codes = {carrier["code"].strip().upper() for carrier in carriers}
    city_names = {
        alias.strip().casefold(): canonical
        for canonical, aliases in cities.items()
        for alias in [canonical, *aliases]
    }
    accepted = []
    for shipment_id in sorted(latest):
        number, record = latest[shipment_id]
        try:
            created_at = parse_datetime(record["created_at"])
            promised_date = parse_date(record["promised_date"])
            if created_at is None:
                raise ValueError("Missing created_at")
        except ValueError:
            rejected.append((number, shipment_id, "BAD_DATE"))
            continue
        try:
            weight = parse_weight(record["weight_kg"])
            if weight is None or weight <= 0:
                raise ValueError("Non-positive weight")
        except ValueError:
            rejected.append((number, shipment_id, "BAD_WEIGHT"))
            continue
        try:
            cost = parse_amount(record["cost"])
            if cost is None or cost <= 0:
                raise ValueError("Non-positive cost")
        except ValueError:
            rejected.append((number, shipment_id, "BAD_COST"))
            continue
        carrier_code = record["carrier_code"].strip().upper()
        if carrier_code not in carrier_codes:
            rejected.append((number, shipment_id, "UNKNOWN_CARRIER"))
            continue
        origin = city_names.get(record["origin_city"].strip().casefold())
        destination = city_names.get(record["dest_city"].strip().casefold())
        if origin is None or destination is None:
            rejected.append((number, shipment_id, "UNKNOWN_CITY"))
            continue
        status = record["status"].strip().lower().replace("-", "_").replace(" ", "_")
        if status == "canceled":
            status = "cancelled"
        if status not in VALID_STATUSES:
            rejected.append((number, shipment_id, "BAD_STATUS"))
            continue
        record.update(
            customer_phone=normalize_phone(record["customer_phone"]),
            carrier_code=carrier_code,
            origin_city=origin,
            dest_city=destination,
            created_at=created_at,
            promised_date=promised_date,
            weight_kg=weight,
            cost=cost,
            currency=record["currency"].strip().upper(),
            status=status,
            updated_at=parse_datetime(record["updated_at"]),
        )
        accepted.append(record)

    # Object columns preserve Python date/datetime/Decimal and literal None.
    clean = pd.DataFrame(accepted, columns=CLEAN_COLUMNS, dtype=object)
    clean["weight_kg"] = clean["weight_kg"].astype(float)
    rejects = pd.DataFrame(sorted(rejected), columns=REJECT_COLUMNS, dtype=object)
    rejects["row"] = rejects["row"].astype("int64")
    return clean, rejects
