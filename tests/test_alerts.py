from pathlib import Path
import json

import pytest

from alerts import Level, Sample, assess, contains, distance, heading_toward, speed

SQUARE = ((0, 0), (10, 0), (10, 10), (0, 10))


@pytest.mark.parametrize(("point", "expected"), [
    ((5, 5), True), ((0, 5), True), ((10, 10), True),
    ((-0.1, 5), False), ((5, 11), False),
])
def test_contains_edges_and_vertices(point, expected):
    assert contains(point, SQUARE) is expected
    assert contains(point, tuple(reversed(SQUARE))) is expected


def test_contains_concave_polygon():
    corner = ((0, 0), (10, 0), (10, 3), (3, 3), (3, 10), (0, 10))
    assert contains((1, 9), corner)
    assert not contains((6, 6), corner)


@pytest.mark.parametrize(("point", "expected"), [
    ((5, 5), 0), ((-3, 5), 3), ((13, 14), 5), ((5, 0), 0),
])
def test_distance_to_polygon(point, expected):
    assert distance(point, SQUARE) == pytest.approx(expected)


def test_speed_uses_replay_clock():
    assert speed((Sample(0, 0, 1), Sample(3, 4, 1.5))) == pytest.approx(10)


def test_one_sample_has_no_velocity():
    assert speed((Sample(1, 1, 0),)) == 0


def test_out_of_order_timestamp_is_rejected():
    with pytest.raises(ValueError, match="increasing"):
        speed((Sample(0, 0, 1), Sample(1, 0, 1)))


@pytest.mark.parametrize(("history", "expected"), [
    ((Sample(-5, 5, 0), Sample(-2, 5, 1)), True),
    ((Sample(-2, 5, 0), Sample(-3, 5, 1)), False),
    ((Sample(-5, 15, 0), Sample(-2, 15, 1)), False),
    ((Sample(-2, 5, 0), Sample(-2, 5, 1)), False),
    ((Sample(-5, 0, 0), Sample(-2, 0, 1)), True),
])
def test_heading_requires_a_forward_intersection(history, expected):
    assert heading_toward(history, SQUARE) is expected


@pytest.mark.parametrize(("history", "level"), [
    ((Sample(-4, 5, 0), Sample(0, 5, 1)), Level.HIGH),
    ((Sample(-5, 5, 0), Sample(-2, 5, 1)), Level.MEDIUM),
    ((Sample(-20, 5, 0), Sample(-10, 5, 1)), Level.LOW),
    ((Sample(-2, 5, 0), Sample(-3, 5, 1)), Level.LOW),
    ((Sample(3, 3, 0),), Level.HIGH),
])
def test_assess_precedence(history, level):
    measured = assess(history, SQUARE, approach_distance=5)
    assert measured.level == level
    assert measured.inside == (level == Level.HIGH)


def test_config_contains_nonzero_polygons_within_plane():
    config = json.loads((Path(__file__).resolve().parents[1] / "config" / "zones.json").read_text())
    assert config["approach_distance_px"] > 0
    assert config["zones"]
    for zone in config["zones"]:
        polygon = zone["polygon"]
        assert len({tuple(point) for point in polygon}) == len(polygon) >= 3
        assert all(0 <= x <= config["width"] and 0 <= y <= config["height"] for x, y in polygon)
        assert any(contains((x + .5, y + .5), polygon)
                   for x in range(min(x for x, _ in polygon), max(x for x, _ in polygon))
                   for y in range(min(y for _, y in polygon), max(y for _, y in polygon)))
