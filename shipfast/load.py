"""T9: idempotent load into PostgreSQL."""
from __future__ import annotations

import pandas as pd
import psycopg

from .cleaning import CLEAN_COLUMNS

DDL = """
CREATE SCHEMA IF NOT EXISTS shipfast;
CREATE TABLE IF NOT EXISTS shipfast.shipments (
    shipment_id    text PRIMARY KEY,
    customer_phone text,
    carrier_code   text NOT NULL,
    origin_city    text NOT NULL,
    dest_city      text NOT NULL,
    created_at     timestamp NOT NULL,
    promised_date  date,
    weight_kg      numeric(10,3) NOT NULL,
    cost           numeric(14,2) NOT NULL,
    currency       char(3) NOT NULL,
    status         text NOT NULL,
    updated_at     timestamp NOT NULL
);
"""


def load_shipments(clean, dsn: str) -> None:
    """Create the table and atomically upsert strictly newer shipment versions."""
    columns = ", ".join(CLEAN_COLUMNS)
    placeholders = ", ".join(["%s"] * len(CLEAN_COLUMNS))
    updates = ", ".join(
        f"{column} = EXCLUDED.{column}"
        for column in CLEAN_COLUMNS if column != "shipment_id"
    )
    # Identifiers come only from our fixed schema; all values use parameters.
    upsert = f"""
        INSERT INTO shipfast.shipments ({columns}) VALUES ({placeholders})
        ON CONFLICT (shipment_id) DO UPDATE SET {updates}
        WHERE EXCLUDED.updated_at > shipfast.shipments.updated_at
    """

    def records():
        for values in clean[CLEAN_COLUMNS].itertuples(index=False, name=None):
            normalized = []
            for value in values:
                if pd.isna(value):
                    value = None
                elif isinstance(value, pd.Timestamp):
                    value = value.to_pydatetime()
                normalized.append(value)
            yield tuple(normalized)

    # psycopg contexts commit on success, roll back on error and close resources.
    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(DDL)
            cursor.executemany(upsert, records())
