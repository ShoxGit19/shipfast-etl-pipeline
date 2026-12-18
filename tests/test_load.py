"""Use SHIPFAST_TEST_DSN only for an explicitly disposable test database."""
import datetime as dt
import os
from decimal import Decimal
from uuid import uuid4

import pandas as pd
import psycopg
import pytest

from shipfast.cleaning import CLEAN_COLUMNS, clean_shipments
from shipfast.load import load_shipments


@pytest.fixture
def test_dsn():
    dsn = os.environ.get("SHIPFAST_TEST_DSN")
    if not dsn:
        pytest.skip("SHIPFAST_TEST_DSN is not set; real PostgreSQL test not run")
    return dsn


def test_real_postgres_upsert_and_rollback(test_dsn, shipment, references):
    shipment_id = "test-" + uuid4().hex
    clean, _ = clean_shipments(pd.DataFrame([dict(shipment, shipment_id=shipment_id)]), *references)
    load_shipments(clean, test_dsn)

    def stored():
        with psycopg.connect(test_dsn) as conn:
            return conn.execute(
                "SELECT cost, updated_at, customer_phone, promised_date, weight_kg, xmin::text "
                "FROM shipfast.shipments WHERE shipment_id = %s", (shipment_id,),
            ).fetchone()

    original = stored()
    load_shipments(clean, test_dsn)
    assert stored() == original  # xmin also unchanged: no equal-timestamp UPDATE.
    older = clean.copy(deep=True)
    older.loc[0, "cost"] = Decimal("99.00")
    older.loc[0, "updated_at"] = dt.datetime(2026, 11, 2)
    load_shipments(older, test_dsn)
    assert stored() == original

    newer = clean.copy(deep=True)
    newer.loc[0, "updated_at"] = dt.datetime(2026, 11, 5)
    newer.loc[0, "cost"] = Decimal("55.55")
    newer.loc[0, "customer_phone"] = None
    newer.loc[0, "promised_date"] = None
    load_shipments(newer, test_dsn)
    actual = stored()
    assert actual[:5] == (Decimal("55.55"), dt.datetime(2026, 11, 5), None, None, Decimal("1.500"))
    assert actual[5] != original[5]

    rollback_id = "rollback-" + uuid4().hex
    invalid = pd.concat([clean, clean], ignore_index=True)
    invalid.loc[0, "shipment_id"] = rollback_id
    invalid.loc[1, "currency"] = "TOO_LONG"
    with pytest.raises(psycopg.Error):
        load_shipments(invalid, test_dsn)
    with psycopg.connect(test_dsn) as conn:
        assert conn.execute(
            "SELECT count(*) FROM shipfast.shipments WHERE shipment_id = %s", (rollback_id,),
        ).fetchone()[0] == 0
    load_shipments(pd.DataFrame(columns=CLEAN_COLUMNS), test_dsn)
