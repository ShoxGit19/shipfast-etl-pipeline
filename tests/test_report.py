import datetime as dt

import pandas as pd

from shipfast.cleaning import CLEAN_COLUMNS, clean_shipments
from shipfast.events import METRIC_COLUMNS
from shipfast.report import REPORT_COLUMNS, carrier_report


def test_report_aggregation_and_cancelled_exclusion(shipment, references):
    raw = pd.DataFrame([
        dict(shipment, shipment_id="A", cost="10", currency="UZS"),
        dict(shipment, shipment_id="B", cost="20", currency="USD"),
        dict(shipment, shipment_id="C", cost="999", status="cancelled"),
        dict(shipment, shipment_id="D", cost="5", carrier_code="OLD", status="lost"),
    ], columns=CLEAN_COLUMNS)
    clean, _ = clean_shipments(raw, *references)
    delivered = dt.datetime(2026, 11, 4)
    metrics = pd.DataFrame([
        ("A", delivered, 10.12, True), ("B", delivered, 20.22, None),
        ("C", delivered, 999.0, False), ("D", None, None, None),
    ], columns=METRIC_COLUMNS, dtype=object)
    calls = []

    def rate(day, currency):
        calls.append((day, currency))
        return 2.0 if currency == "UZS" else 1.0

    report = carrier_report(clean, metrics, references[0], rate)
    assert list(report.columns) == REPORT_COLUMNS
    assert report.carrier_code.tolist() == ["NEW", "OLD", "ZERO"]
    rows = report.set_index("carrier_code")
    assert rows.loc["NEW", "shipments"] == 2
    assert rows.loc["NEW", "delivered"] == 2
    assert rows.loc["NEW", "on_time_rate"] == 1.0
    assert rows.loc["NEW", "avg_transit_hours"] == 15.17
    assert rows.loc["NEW", "revenue_usd"] == 25.0
    assert rows.loc["OLD", "revenue_usd"] == 5.0
    assert rows.loc["OLD", "on_time_rate"] is None
    assert rows.loc["ZERO", "shipments"] == 0
    assert rows.loc["ZERO", "avg_transit_hours"] is None
    assert calls == [(dt.date(2026, 11, 3), "UZS"),
                     (dt.date(2026, 11, 3), "USD"), (dt.date(2026, 11, 3), "USD")]


def test_no_intermediate_revenue_rounding(shipment, references):
    raw = pd.DataFrame([dict(shipment, shipment_id=str(n), cost="0.01") for n in range(3)])
    clean, _ = clean_shipments(raw, *references)
    report = carrier_report(clean, pd.DataFrame(columns=METRIC_COLUMNS), references[0], lambda *_: 3.0)
    assert report.iloc[0].revenue_usd == 0.01
    assert report.iloc[0].shipments == 3


def test_all_empty_and_all_cancelled(shipment, references):
    metrics = pd.DataFrame(columns=METRIC_COLUMNS)
    for records in [[], [dict(shipment, status="cancelled")]]:
        clean, _ = clean_shipments(pd.DataFrame(records, columns=CLEAN_COLUMNS), *references)
        report = carrier_report(clean, metrics, references[0], lambda *_: 1 / 0)
        assert len(report) == 3
        assert report.shipments.tolist() == [0, 0, 0]
        assert report.revenue_usd.tolist() == [0.0, 0.0, 0.0]
