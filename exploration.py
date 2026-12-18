"""Explore shipments and reconcile cleaning without API or DB writes.

Run: python exploration.py [--data PATH]
The production cleaning function is reused so exploration cannot drift from T4.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from shipfast.cleaning import clean_shipments, load_reference, read_shipments


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data", type=Path, default=Path(__file__).resolve().parent / "data"
    )
    args = parser.parse_args(argv)
    carriers, cities = load_reference(args.data)
    raw = read_shipments(args.data / "shipments.csv")
    print("Dataset shape:", raw.shape)
    print("\nColumn types:")
    print(raw.dtypes.to_string())
    print("\nEmpty or whitespace-only values:")
    print(raw.apply(lambda column: column.str.strip().eq("").sum()).to_string())
    print("\nRaw status distribution:")
    print(raw["status"].value_counts().to_string())
    print("\nRaw currency distribution:")
    print(raw["currency"].value_counts().to_string())

    clean, rejects = clean_shipments(raw, carriers, cities)
    counts = rejects["reason"].value_counts().to_dict()
    ids = raw["shipment_id"].str.strip()
    dropped = int(ids[ids.ne("")].duplicated().sum())
    print("\nCleaning reconciliation:")
    print(f"{'Stage':<22} {'Input':>8} {'Rejected':>8} {'Dropped':>8} {'Remaining':>10}")
    remaining = len(raw)
    for reason in ["MISSING_ID", "DEDUPLICATION", "BAD_DATE", "BAD_WEIGHT",
                   "BAD_COST", "UNKNOWN_CARRIER", "UNKNOWN_CITY", "BAD_STATUS"]:
        rejected = counts.get(reason, 0)
        removed = dropped if reason == "DEDUPLICATION" else 0
        before = remaining
        remaining -= rejected + removed
        print(f"{reason:<22} {before:>8} {rejected:>8} {removed:>8} {remaining:>10}")
    if len(raw) != len(clean) + len(rejects) + dropped or remaining != len(clean):
        raise RuntimeError("Cleaning reconciliation failed")
    print(f"\nRaw: {len(raw)}, clean: {len(clean)}, rejects: {len(rejects)}, dropped: {dropped}")
    print("\nClean sample (parsed and normalized):")
    print(clean.head().to_string(index=False))
    print("\nReject sample (original row numbers):")
    print(rejects.head().to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
