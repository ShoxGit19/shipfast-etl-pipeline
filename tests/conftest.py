"""Synthetic reference data independent of the public dataset."""
import pytest


@pytest.fixture
def references():
    return (
        [{"code": "NEW", "name": "New Carrier", "active": True},
         {"code": "OLD", "name": "Inactive Carrier", "active": False},
         {"code": "ZERO", "name": "Empty Carrier", "active": True}],
        {"Alpha": ["АЛЬФА", "a city"], "Beta": ["b city"]},
    )


@pytest.fixture
def shipment():
    return dict(
        shipment_id="S1", customer_phone="90-123-45-67", carrier_code="NEW",
        origin_city="Alpha", dest_city="Beta", created_at="2026-11-03 10:00:00",
        promised_date="2026-11-04", weight_kg="1500g", cost="$12.50",
        currency=" usd ", status="in transit", updated_at="2026-11-03 11:00:00",
    )
