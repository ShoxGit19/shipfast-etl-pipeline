"""T10: the pipeline.

    python -m shipfast.main --data data --out out \
        --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path
import sys

import pandas as pd
import psycopg

from .api import ApiClient, ApiError
from .cleaning import clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .load import load_shipments
from .report import carrier_report


def _write_csv(frame: pd.DataFrame, path: Path, decimals: dict[str, int]) -> None:
    """Serialize each column explicitly without changing the input DataFrame."""
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(frame.columns)
        for values in frame.itertuples(index=False, name=None):
            formatted = []
            for column, value in zip(frame.columns, values):
                if pd.isna(value):
                    formatted.append("")
                elif column == "on_time":
                    formatted.append("true" if value else "false")
                elif column in decimals:
                    formatted.append(f"{value:.{decimals[column]}f}")
                elif isinstance(value, dt.datetime):
                    formatted.append(value.isoformat(sep=" ", timespec="seconds"))
                elif isinstance(value, dt.date):
                    formatted.append(value.isoformat())
                else:
                    formatted.append(value)
            writer.writerow(formatted)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    try:
        data_dir = Path(a.data)
        carriers, cities = load_reference(data_dir)
        raw = read_shipments(data_dir / "shipments.csv")
        clean, rejects = clean_shipments(raw, carriers, cities)
        events, event_stats = read_events(data_dir / "events")
        metrics = delivery_metrics(clean, events)
        client = ApiClient(a.api_url, a.api_key)
        report = carrier_report(clean, metrics, carriers, client.get_rate)
        customers = client.get_all_customers()
        if a.dsn:
            load_shipments(clean, a.dsn)

        output = Path(a.out)
        output.mkdir(parents=True, exist_ok=True)
        _write_csv(clean, output / "clean_shipments.csv", {"weight_kg": 3, "cost": 2})
        _write_csv(rejects, output / "rejects.csv", {})
        _write_csv(metrics, output / "delivery_metrics.csv", {"transit_hours": 2})
        _write_csv(report, output / "carrier_report.csv", {
            "on_time_rate": 4, "avg_transit_hours": 2, "revenue_usd": 2,
        })
        summary = {
            "rows_read": len(raw),
            "clean": len(clean),
            "rejected": len(rejects),
            "rejects_by_reason": {
                reason: int(count)
                for reason, count in sorted(rejects["reason"].value_counts().items())
            },
            "events": event_stats,
            "customers": len(customers),
        }
        (output / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    except (ApiError, OSError, ValueError, KeyError, psycopg.Error) as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
