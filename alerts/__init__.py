"""Pure geometry and alert rules for replay coordinates."""
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from math import hypot

Point = tuple[float, float]
Polygon = Sequence[Point]
EPSILON = 1e-9


class Level(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class Sample:
    x: float
    y: float
    seconds: float

    @property
    def point(self) -> Point:
        return self.x, self.y


@dataclass(frozen=True)
class Assessment:
    level: Level
    distance_px: float
    speed_px_s: float
    toward: bool
    inside: bool


def _edges(polygon: Polygon):
    return zip(polygon, (*polygon[1:], polygon[0]))


def _segment_distance(point: Point, a: Point, b: Point) -> float:
    x, y = point
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_squared = dx * dx + dy * dy
    if not length_squared:
        return hypot(x - a[0], y - a[1])
    projection = ((x - a[0]) * dx + (y - a[1]) * dy) / length_squared
    fraction = min(1.0, max(0.0, projection))
    return hypot(x - (a[0] + fraction * dx), y - (a[1] + fraction * dy))


def contains(point: Point, polygon: Polygon) -> bool:
    """Return true inside a simple polygon, including its boundary."""
    x, y = point
    inside = False
    for a, b in _edges(polygon):
        if _segment_distance(point, a, b) <= EPSILON:
            return True
        if (a[1] > y) != (b[1] > y):
            crossing = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x < crossing:
                inside = not inside
    return inside


def distance(point: Point, polygon: Polygon) -> float:
    """Measure distance to the polygon, which is zero inside."""
    if contains(point, polygon):
        return 0.0
    return min(_segment_distance(point, a, b) for a, b in _edges(polygon))


def _velocity(history: Sequence[Sample]) -> Point:
    if len(history) < 2:
        return 0.0, 0.0
    if any(not b.seconds > a.seconds for a, b in zip(history, history[1:])):
        raise ValueError("Replay timestamps must be strictly increasing")
    first, last = history[0], history[-1]
    duration = last.seconds - first.seconds
    return (last.x - first.x) / duration, (last.y - first.y) / duration


def speed(history: Sequence[Sample]) -> float:
    return hypot(*_velocity(history))


def _heading(point: Point, velocity: Point, polygon: Polygon) -> bool:
    dx, dy = velocity
    if hypot(dx, dy) <= EPSILON:
        return False
    for a, b in _edges(polygon):
        ax, ay = a[0] - point[0], a[1] - point[1]
        ex, ey = b[0] - a[0], b[1] - a[1]
        cross = dx * ey - dy * ex
        if abs(cross) <= EPSILON:
            if abs(ax * dy - ay * dx) <= EPSILON:
                if max(ax * dx + ay * dy, (ax + ex) * dx + (ay + ey) * dy) >= 0:
                    return True
            continue
        ray = (ax * ey - ay * ex) / cross
        segment = (ax * dy - ay * dx) / cross
        if ray >= 0 and 0 <= segment <= 1:
            return True
    return False


def heading_toward(history: Sequence[Sample], polygon: Polygon) -> bool:
    return bool(history) and _heading(history[-1].point, _velocity(history), polygon)


def assess(history: Sequence[Sample], polygon: Polygon, approach_distance: float) -> Assessment:
    """Apply boundary, proximity and heading rules from the latest replay history."""
    if not history:
        raise ValueError("Alert assessment requires at least one position")
    point = history[-1].point
    velocity = _velocity(history)
    gap = distance(point, polygon)
    inside = gap == 0
    toward = not inside and _heading(point, velocity, polygon)
    if inside:
        level = Level.HIGH
    elif toward and gap <= approach_distance:
        level = Level.MEDIUM
    else:
        level = Level.LOW
    return Assessment(level, gap, hypot(*velocity), toward, inside)
