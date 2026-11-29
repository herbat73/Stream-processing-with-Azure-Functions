"""Wire-format contract: both generator producers must emit exactly the fields of
contracts/vehicle-event.sample.json, which the Function App's tests parse too
(BACKWARD_COMPATIBILITY.md §1)."""

import json
from datetime import datetime, timezone
from pathlib import Path

from vehicle_generator.generator import VehicleEventGenerator
from vehicle_generator.models import Route, Vehicle, VehiclePosition

FIXTURE = Path(__file__).resolve().parents[2] / "contracts" / "vehicle-event.sample.json"
CONTRACT_KEYS = set(json.loads(FIXTURE.read_text(encoding="utf-8")))


def make_vehicle() -> Vehicle:
    route = Route(tag="M1", title="Test", waypoints=[(40.70, -74.00), (40.71, -74.01)])
    return Vehicle(id="nyc-transit-M1-0001", route=route)


def test_fixture_is_the_full_contract() -> None:
    assert CONTRACT_KEYS == {
        "agency", "routeTag", "vehicleId", "lat", "lon",
        "heading", "speedKmHr", "timestamp", "predictable",
    }


def test_to_dict_matches_the_contract() -> None:
    position = VehiclePosition(
        agency="a", route_tag="r", vehicle_id="v", lat=0.0, lon=0.0,
        heading=0.0, speed_km_hr=0.0, timestamp=datetime.now(timezone.utc),
    )

    assert set(position.to_dict()) == CONTRACT_KEYS


async def test_high_throughput_producer_matches_the_contract() -> None:
    # Constructing the generator stores names only; no client or credential is created.
    generator = VehicleEventGenerator("ns.servicebus.windows.net", "vehicle-events")
    now = datetime.now(timezone.utc)

    event = await generator._create_event_data_optimized(
        make_vehicle(), "nyc-transit", now, now.isoformat()
    )

    body = json.loads(event.body_as_str())
    assert set(body) == CONTRACT_KEYS
    assert body["vehicleId"] == "nyc-transit-M1-0001"
