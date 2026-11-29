"""Unit tests for the generator's data models."""

from datetime import datetime, timezone

import pytest

from vehicle_generator.models import Route, Vehicle, VehiclePosition


def make_route() -> Route:
    # Two points one degree of longitude apart on the equator (~111.19 km).
    return Route(tag="R1", title="Test route", waypoints=[(0.0, 0.0), (0.0, 1.0)])


def test_to_dict_uses_wire_field_names_and_iso_timestamp() -> None:
    ts = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    position = VehiclePosition(
        agency="a", route_tag="R1", vehicle_id="v1", lat=1.5, lon=2.5,
        heading=90.0, speed_km_hr=30.0, timestamp=ts, predictable=False,
    )

    data = position.to_dict()

    assert data["routeTag"] == "R1"
    assert data["vehicleId"] == "v1"
    assert data["speedKmHr"] == 30.0
    assert data["predictable"] is False
    assert datetime.fromisoformat(data["timestamp"]) == ts


def test_distance_between_points() -> None:
    route = make_route()

    assert route.get_distance_between_points((0.0, 0.0), (0.0, 1.0)) == pytest.approx(111.19, abs=0.01)
    assert route.get_distance_between_points((10.0, 20.0), (10.0, 20.0)) == 0.0


def test_advance_moves_vehicle_forward_along_the_segment() -> None:
    vehicle = Vehicle(id="v1", route=make_route(), speed_km_hr=36.0)

    vehicle.advance(time_step_seconds=60)  # 0.6 km of ~111 km

    lat, lon = vehicle.get_current_position()
    assert vehicle.current_waypoint_index == 0
    assert 0.0 < vehicle.progress_to_next_waypoint < 0.01
    assert lat == pytest.approx(0.0)
    assert 0.0 < lon < 0.01


def test_advance_wraps_to_route_start_at_the_end() -> None:
    vehicle = Vehicle(id="v1", route=make_route(), speed_km_hr=1000.0)

    vehicle.advance(time_step_seconds=3600)  # 1000 km, past the last waypoint

    assert vehicle.current_waypoint_index == 0
    assert vehicle.progress_to_next_waypoint == 0.0
