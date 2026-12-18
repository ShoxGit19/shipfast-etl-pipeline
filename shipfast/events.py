"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .parsing import parse_datetime

EVENT_COLUMNS = ["event_id", "shipment_id", "type", "ts"]
METRIC_COLUMNS = ["shipment_id", "delivered_at", "transit_hours", "on_time"]


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    stats = dict(files=0, lines=0, bad_lines=0, duplicates=0, events=0)
    seen = set()
    records = []
    for path in sorted(Path(folder).glob("*.jsonl")):
        if not path.is_file():
            continue
        stats["files"] += 1
        with path.open(encoding="utf-8") as source:
            for line in source:
                if not line.strip():
                    continue
                stats["lines"] += 1
                try:
                    record = json.loads(line)
                    if not isinstance(record, dict) or any(
                        not isinstance(record.get(key), str)
                        or not record[key].strip()
                        for key in EVENT_COLUMNS
                    ):
                        raise ValueError("Missing or empty event field")
                    timestamp = parse_datetime(record["ts"])
                    if timestamp is None:
                        raise ValueError("Missing timestamp")
                except (ValueError, TypeError):
                    stats["bad_lines"] += 1
                    continue
                if record["event_id"] in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(record["event_id"])
                records.append(
                    (record["event_id"], record["shipment_id"], record["type"], timestamp)
                )
    events = pd.DataFrame(records, columns=EVENT_COLUMNS, dtype=object)
    events = events.sort_values(["ts", "event_id"]).reset_index(drop=True)
    stats["events"] = len(events)
    return events, stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    columns = ["shipment_id", "created_at", "promised_date", "status"]
    shipments = {
        row.shipment_id: row for row in clean[columns].itertuples(index=False)
    }
    earliest = {}
    for event in events.itertuples(index=False):
        shipment = shipments.get(event.shipment_id)
        if (
            shipment is None
            or shipment.status == "cancelled"
            or event.type != "delivered"
            or event.ts < shipment.created_at
        ):
            continue
        previous = earliest.get(event.shipment_id)
        if previous is None or event.ts < previous:
            earliest[event.shipment_id] = event.ts

    records = []
    for shipment_id, shipment in sorted(shipments.items()):
        delivered_at = earliest.get(shipment_id)
        hours = None
        on_time = None
        if delivered_at is not None:
            hours = round(
                (delivered_at - shipment.created_at).total_seconds() / 3600, 2
            )
            if pd.notna(shipment.promised_date):
                on_time = delivered_at.date() <= shipment.promised_date
        records.append((shipment_id, delivered_at, hours, on_time))
    return pd.DataFrame(records, columns=METRIC_COLUMNS, dtype=object)
