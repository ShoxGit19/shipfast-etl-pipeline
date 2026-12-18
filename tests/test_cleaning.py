import datetime as dt
from decimal import Decimal

import pandas as pd
import pytest

from shipfast.cleaning import CLEAN_COLUMNS, clean_shipments


def frame(rows):
    return pd.DataFrame(rows, columns=CLEAN_COLUMNS)


def test_empty_schema(references):
    clean, rejects = clean_shipments(frame([]), *references)
    assert clean.empty and rejects.empty
    assert list(clean.columns) == CLEAN_COLUMNS
    assert list(rejects.columns) == ["row", "shipment_id", "reason"]
    assert rejects["row"].dtype.kind == "i"


def test_normalization_types_and_no_mutation(shipment, references):
    raw = frame([dict(shipment, shipment_id=" S1 ", carrier_code=" old ",
                      origin_city=" АЛЬФА ", dest_city=" B CITY ",
                      customer_phone="bad", promised_date="", status="Canceled")])
    original = raw.copy(deep=True)
    clean, rejects = clean_shipments(raw, *references)
    pd.testing.assert_frame_equal(raw, original)
    assert rejects.empty
    row = clean.iloc[0]
    assert row.shipment_id == "S1"
    assert row.customer_phone is None
    assert row.carrier_code == "OLD"
    assert (row.origin_city, row.dest_city) == ("Alpha", "Beta")
    assert type(row.created_at) is dt.datetime and row.created_at.tzinfo is None
    assert row.promised_date is None
    assert row.weight_kg == 1.5
    assert row.cost == Decimal("12.50") and row.cost.as_tuple().exponent == -2
    assert row.currency == "USD" and row.status == "cancelled"


def test_deduplication_ties_and_original_position(shipment, references):
    raw = frame([
        dict(shipment, shipment_id=" B ", cost="1"),
        dict(shipment, shipment_id="B", cost="2"),
        dict(shipment, shipment_id="A", updated_at="2026-11-02 00:00:00"),
        dict(shipment, shipment_id=" "),
        dict(shipment, shipment_id="B", cost="3", updated_at="2026-11-02 00:00:00"),
    ])
    raw.index = [90, 3, 17, 200, -1]
    clean, rejects = clean_shipments(raw, *references)
    assert clean.shipment_id.tolist() == ["A", "B"]
    assert clean.iloc[1].cost == Decimal("2.00")
    assert rejects.to_dict("records") == [dict(row=4, shipment_id="", reason="MISSING_ID")]
    assert len(raw) == len(clean) + len(rejects) + 2


def test_invalid_latest_never_falls_back(shipment, references):
    raw = frame([shipment, dict(shipment, cost="free", updated_at="2026-11-04 00:00:00")])
    clean, rejects = clean_shipments(raw, *references)
    assert clean.empty
    assert rejects.to_dict("records") == [dict(row=2, shipment_id="S1", reason="BAD_COST")]


@pytest.mark.parametrize("changes,reason", [
    ({"created_at": "", "weight_kg": "bad", "cost": "bad"}, "BAD_DATE"),
    ({"promised_date": "soon", "weight_kg": "bad"}, "BAD_DATE"),
    ({"weight_kg": "0", "cost": "free", "carrier_code": "?"}, "BAD_WEIGHT"),
    ({"weight_kg": "-1"}, "BAD_WEIGHT"),
    ({"weight_kg": ""}, "BAD_WEIGHT"),
    ({"cost": "0", "carrier_code": "?", "origin_city": "?"}, "BAD_COST"),
    ({"cost": "-1"}, "BAD_COST"),
    ({"cost": "N/A"}, "BAD_COST"),
    ({"carrier_code": "?", "origin_city": "?", "status": "?"}, "UNKNOWN_CARRIER"),
    ({"origin_city": "?", "dest_city": "?", "status": "?"}, "UNKNOWN_CITY"),
    ({"status": "deliverd"}, "BAD_STATUS"),
    ({"status": "in  transit"}, "BAD_STATUS"),
])
def test_first_validation_reason(shipment, references, changes, reason):
    clean, rejects = clean_shipments(frame([dict(shipment, **changes)]), *references)
    assert clean.empty
    assert rejects.to_dict("records") == [dict(row=1, shipment_id="S1", reason=reason)]


def test_reject_order_and_all_invalid(shipment, references):
    raw = frame([dict(shipment, shipment_id="Z", status="?"),
                 dict(shipment, shipment_id="A", cost="free")])
    clean, rejects = clean_shipments(raw, *references)
    assert clean.empty and list(clean.columns) == CLEAN_COLUMNS
    assert rejects["row"].tolist() == [1, 2]
    assert rejects["reason"].tolist() == ["BAD_STATUS", "BAD_COST"]
