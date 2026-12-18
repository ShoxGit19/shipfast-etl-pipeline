"""T8: carrier report."""
from __future__ import annotations

from decimal import Decimal

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(
    clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate,
) -> pd.DataFrame:
    """Aggregate non-cancelled shipments, retaining every reference carrier."""
    metrics_by_id = {
        row.shipment_id: row for row in metrics.itertuples(index=False)
    }
    totals = {}
    for shipment in clean.itertuples(index=False):
        if shipment.status == "cancelled":
            continue
        total = totals.setdefault(
            shipment.carrier_code,
            dict(
                shipments=0, delivered=0, on_time=0, known_on_time=0,
                hours=0.0, hours_count=0, revenue=Decimal("0"),
            ),
        )
        total["shipments"] += 1
        rate = Decimal(str(get_rate(shipment.created_at.date(), shipment.currency)))
        total["revenue"] += shipment.cost / rate
        metric = metrics_by_id.get(shipment.shipment_id)
        if metric is None:
            continue
        if pd.notna(metric.delivered_at):
            total["delivered"] += 1
            if pd.notna(metric.transit_hours):
                total["hours"] += metric.transit_hours
                total["hours_count"] += 1
        if pd.notna(metric.on_time):
            total["known_on_time"] += 1
            total["on_time"] += int(metric.on_time)

    records = []
    for carrier in sorted(carriers, key=lambda item: item["code"]):
        total = totals.get(carrier["code"])
        if total is None:
            records.append((carrier["code"], carrier["name"], 0, 0, None, None, 0.0))
            continue
        on_time_rate = (
            round(total["on_time"] / total["known_on_time"], 4)
            if total["known_on_time"] else None
        )
        hours = (
            round(total["hours"] / total["hours_count"], 2)
            if total["hours_count"] else None
        )
        revenue = float(total["revenue"].quantize(Decimal("0.01")))
        records.append((
            carrier["code"], carrier["name"], total["shipments"],
            total["delivered"], on_time_rate, hours, revenue,
        ))
    return pd.DataFrame(records, columns=REPORT_COLUMNS, dtype=object)
