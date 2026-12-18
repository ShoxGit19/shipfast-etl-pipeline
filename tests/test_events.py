import datetime as dt
import json

import pandas as pd

from shipfast.events import EVENT_COLUMNS, METRIC_COLUMNS, delivery_metrics, read_events


def event(event_id="E1", **changes):
    record = dict(event_id=event_id, shipment_id="unknown", type="delivered",
                  ts="2026-12-31T23:00:00Z")
    record.update(changes)
    return record


def test_empty_events(tmp_path):
    events, stats = read_events(tmp_path)
    assert events.empty and list(events.columns) == EVENT_COLUMNS
    assert stats == dict(files=0, lines=0, bad_lines=0, duplicates=0, events=0)


def test_file_order_first_valid_occurrence_and_stats(tmp_path):
    original = event()
    # Create b first: filesystem creation order must not decide the winner.
    (tmp_path / "b.jsonl").write_text(
        json.dumps(dict(original, ts="2027-01-02T00:00:00Z")) + "\n",
        encoding="utf-8",
    )
    lines = ["", "  ", "[]", "null", "{broken", "{}",
             json.dumps(dict(original, ts="bad")),
             json.dumps(original),
             json.dumps(dict(original, event_id="E2", ts="2027-01-01T04:00:00+05:00")),
             json.dumps(dict(original, event_id="E3", shipment_id="")),
             json.dumps(dict(original, ts="invalid"))]
    (tmp_path / "a.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (tmp_path / "ignored.txt").write_text("broken", encoding="utf-8")
    events, stats = read_events(tmp_path)
    assert stats == dict(files=2, lines=10, bad_lines=7, duplicates=1, events=2)
    assert events.event_id.tolist() == ["E1", "E2"]
    assert events.ts.tolist() == [dt.datetime(2027, 1, 1, 4)] * 2
    assert events.iloc[0].shipment_id == "unknown"


def test_empty_metrics():
    clean = pd.DataFrame(columns=["shipment_id", "created_at", "promised_date", "status"])
    result = delivery_metrics(clean, pd.DataFrame(columns=EVENT_COLUMNS))
    assert result.empty and list(result.columns) == METRIC_COLUMNS


def test_delivery_business_rules():
    created = dt.datetime(2026, 11, 3, 23)
    clean = pd.DataFrame([
        ("C", created, dt.date(2026, 11, 4), "cancelled"),
        ("A", created, dt.date(2026, 11, 4), "in_transit"),
        ("B", created, None, "delivered"),
        ("D", created, dt.date(2026, 11, 4), "delivered"),
        ("L", created, dt.date(2026, 11, 3), "lost"),
    ], columns=["shipment_id", "created_at", "promised_date", "status"], dtype=object)
    events = pd.DataFrame([
        ("E1", "A", "delivered", created - dt.timedelta(seconds=1)),
        ("E2", "A", "delivered", created + dt.timedelta(hours=10)),
        ("E3", "A", "delivered", created + dt.timedelta(seconds=3661)),
        ("E4", "A", "picked_up", created),
        ("E5", "C", "delivered", created),
        ("E6", "B", "delivered", created),
        ("E7", "L", "delivered", created + dt.timedelta(hours=2)),
        ("E8", "unknown", "delivered", created),
    ], columns=EVENT_COLUMNS, dtype=object)
    result = delivery_metrics(clean, events)
    assert result.shipment_id.tolist() == ["A", "B", "C", "D", "L"]
    rows = result.set_index("shipment_id")
    assert rows.loc["A", "delivered_at"] == created + dt.timedelta(seconds=3661)
    assert rows.loc["A", "transit_hours"] == 1.02
    assert rows.loc["A", "on_time"] is True
    assert rows.loc["B", "transit_hours"] == 0.0
    assert rows.loc["B", "on_time"] is None
    assert rows.loc["C", "delivered_at"] is None
    assert rows.loc["D", "delivered_at"] is None
    assert rows.loc["L", "on_time"] is False
