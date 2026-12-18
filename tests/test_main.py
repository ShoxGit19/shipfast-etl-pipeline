import csv
import datetime as dt
from decimal import Decimal
import json
import os
import subprocess
import sys
import threading

import pandas as pd
import pytest

from mock_api.server import make_server
from shipfast.cleaning import CLEAN_COLUMNS
from shipfast.events import METRIC_COLUMNS
from shipfast.main import _write_csv, main
from shipfast.report import REPORT_COLUMNS


def test_cli_with_real_mock_api_and_repeatable_output(tmp_path, shipment, references):
    data = tmp_path / "input"
    data.mkdir()
    (data / "events").mkdir()
    (data / "carriers.json").write_text(
        json.dumps({"carriers": references[0]}), encoding="utf-8",
    )
    (data / "cities.json").write_text(json.dumps(references[1]), encoding="utf-8")
    with (data / "shipments.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CLEAN_COLUMNS)
        writer.writeheader()
        writer.writerows([
            dict(shipment, shipment_id="A", promised_date="", customer_phone="bad"),
            dict(shipment, shipment_id="B", currency="UZS", cost="125000", status="created"),
            dict(shipment, shipment_id="C", cost="free"),
            dict(shipment, shipment_id=" "),
        ])
    event = dict(event_id="E1", shipment_id="B", type="delivered", ts="2026-11-03T06:00:00Z")
    (data / "events" / "one.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")
    customers = tmp_path / "customers.json"
    customers.write_text(json.dumps([{"customer_id": str(n)} for n in range(103)]), encoding="utf-8")
    server = make_server(port=0, key="different-key", customers_path=str(customers),
                         flaky=True, slow_seconds=0.01)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    output = tmp_path / "nested" / "out"
    args = ["--data", str(data), "--out", str(output), "--api-url",
            f"http://127.0.0.1:{server.server_port}", "--api-key", "different-key"]
    dsn = os.environ.get("SHIPFAST_TEST_DSN")
    if dsn:
        args += ["--dsn", dsn]
    try:
        command = [sys.executable, "-B", "-m", "shipfast.main", *args]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        first = {p.name: p.read_bytes() for p in output.iterdir()}
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        assert {p.name: p.read_bytes() for p in output.iterdir()} == first
    finally:
        server.shutdown()
        server.server_close()
        worker.join()

    assert set(first) == {"clean_shipments.csv", "rejects.csv", "delivery_metrics.csv",
                          "carrier_report.csv", "summary.json"}
    summary = json.loads(first["summary.json"])
    assert summary == dict(rows_read=4, clean=2, rejected=2,
                           rejects_by_reason={"BAD_COST": 1, "MISSING_ID": 1},
                           events=dict(files=1, lines=1, bad_lines=0, duplicates=0, events=1),
                           customers=103)

    def rows(name):
        with (output / name).open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            return reader.fieldnames, list(reader)

    columns, clean = rows("clean_shipments.csv")
    assert columns == CLEAN_COLUMNS
    assert clean[0]["cost"] == "12.50" and clean[0]["weight_kg"] == "1.500"
    assert clean[0]["promised_date"] == "" and clean[0]["customer_phone"] == ""
    assert clean[0]["created_at"] == "2026-11-03 10:00:00"
    columns, metrics = rows("delivery_metrics.csv")
    assert columns == METRIC_COLUMNS
    assert metrics[0]["on_time"] == "" and metrics[0]["delivered_at"] == ""
    assert metrics[1]["on_time"] == "true" and metrics[1]["transit_hours"] == "1.00"
    columns, report = rows("carrier_report.csv")
    assert columns == REPORT_COLUMNS
    assert report[0]["on_time_rate"] == "1.0000"
    assert report[0]["avg_transit_hours"] == "1.00"
    assert report[-1]["on_time_rate"] == "" and report[-1]["revenue_usd"] == "0.00"


def test_missing_input_returns_nonzero(tmp_path, capsys):
    code = main(["--data", str(tmp_path / "missing"), "--out", str(tmp_path / "out"),
                 "--api-url", "http://127.0.0.1:1", "--api-key", "x"])
    assert code == 1 and "Pipeline failed:" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_serializer_padding_nulls_and_booleans(tmp_path):
    data = pd.DataFrame([
        (dt.datetime(1, 1, 1), dt.date(1, 1, 1), Decimal("1.20"), False),
        (None, None, None, True),
        (pd.NaT, None, float("nan"), None),
    ], columns=["created_at", "promised_date", "cost", "on_time"], dtype=object)
    original = data.copy(deep=True)
    path = tmp_path / "out.csv"
    _write_csv(data, path, {"cost": 2})
    with path.open(encoding="utf-8", newline="") as source:
        assert list(csv.reader(source)) == [
            ["created_at", "promised_date", "cost", "on_time"],
            ["0001-01-01 00:00:00", "0001-01-01", "1.20", "false"],
            ["", "", "", "true"], ["", "", "", ""],
        ]
    pd.testing.assert_frame_equal(data, original)


@pytest.mark.parametrize("kind", ["empty", "all_invalid"])
def test_no_valid_shipments_still_writes_all_outputs(tmp_path, references, shipment, monkeypatch, kind):
    data = tmp_path / "data"
    data.mkdir()
    (data / "events").mkdir()
    (data / "carriers.json").write_text(json.dumps({"carriers": references[0]}), encoding="utf-8")
    (data / "cities.json").write_text(json.dumps(references[1]), encoding="utf-8")
    with (data / "shipments.csv").open("w", encoding="utf-8", newline="") as source:
        writer = csv.DictWriter(source, fieldnames=CLEAN_COLUMNS)
        writer.writeheader()
        if kind == "all_invalid":
            writer.writerow(dict(shipment, cost="free"))
    monkeypatch.setattr("shipfast.api.ApiClient.get_all_customers", lambda self: [])
    output = tmp_path / "out"
    assert main(["--data", str(data), "--out", str(output),
                 "--api-url", "http://127.0.0.1:1", "--api-key", "x"]) == 0
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert summary["clean"] == 0
    assert summary["rows_read"] == summary["rejected"] == (1 if kind == "all_invalid" else 0)
    assert len(list(output.iterdir())) == 5
    assert (output / "clean_shipments.csv").read_text(encoding="utf-8").strip() == ",".join(CLEAN_COLUMNS)
