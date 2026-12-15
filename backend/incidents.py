"""Validated replay zones and storage for incident state."""
from pathlib import Path

from pydantic import BaseModel, Field as Validate, FiniteFloat, model_validator
from sqlalchemy import UniqueConstraint
from sqlmodel import Field, Session, SQLModel, select

from alerts import Level

SEVERITY = {Level.LOW: 0, Level.MEDIUM: 1, Level.HIGH: 2}


class Zone(BaseModel):
    id: str = Validate(min_length=1, max_length=60, pattern=r"^[a-z0-9-]+$")
    name: str = Validate(min_length=1, max_length=100)
    polygon: list[tuple[FiniteFloat, FiniteFloat]] = Validate(min_length=3, max_length=64)

    @model_validator(mode="after")
    def check_polygon(self):
        if len(set(self.polygon)) != len(self.polygon):
            raise ValueError("The zone polygon must have distinct points")
        edges = list(zip(self.polygon, self.polygon[1:] + self.polygon[:1]))
        area = sum(ax * by - bx * ay for (ax, ay), (bx, by) in edges)
        if abs(area) < 1e-9:
            raise ValueError("The zone polygon must enclose an area")
        for index, (a, b) in enumerate(edges):
            for c, d in edges[index + 2:]:
                if a == d:
                    continue
                if _segments_cross(a, b, c, d):
                    raise ValueError("The zone polygon must not intersect itself")
        return self


def _segments_cross(a, b, c, d):
    def cross(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    if any(min(max(a[k], b[k]), max(c[k], d[k])) < max(min(a[k], b[k]), min(c[k], d[k]))
           for k in (0, 1)):
        return False
    return cross(a, b, c) * cross(a, b, d) <= 0 and cross(c, d, a) * cross(c, d, b) <= 0


class ZoneConfig(BaseModel):
    width: int = Validate(gt=0, le=8192)
    height: int = Validate(gt=0, le=8192)
    approach_distance_px: FiniteFloat = Validate(gt=0)
    zones: list[Zone] = Validate(min_length=1, max_length=32)

    @model_validator(mode="after")
    def check_zones(self):
        if len({zone.id for zone in self.zones}) != len(self.zones):
            raise ValueError("Zone IDs must be unique")
        for zone in self.zones:
            if any(not (0 <= x <= self.width and 0 <= y <= self.height) for x, y in zone.polygon):
                raise ValueError(f"Zone {zone.id} extends beyond the replay plane")
        return self

    @classmethod
    def load(cls, path: Path):
        return cls.model_validate_json(path.read_text(encoding="utf-8"))


class Incident(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("replay_id", "track_id", "zone_id"),)

    id: int | None = Field(default=None, primary_key=True)
    replay_id: str = Field(index=True)
    track_id: str
    zone_id: str
    first_seen_s: float
    max_level: Level
    breached_at_s: float | None = None


def record_incident(session: Session, replay_id, track_id, zone_id, first_seen, level, seconds):
    incident = session.exec(select(Incident).where(Incident.replay_id == replay_id,
                                                   Incident.track_id == track_id,
                                                   Incident.zone_id == zone_id)).one_or_none()
    if incident is None:
        incident = Incident(replay_id=replay_id, track_id=track_id, zone_id=zone_id,
                            first_seen_s=first_seen, max_level=level)
    if SEVERITY[level] > SEVERITY[incident.max_level]:
        incident.max_level = level
    if level == Level.HIGH and incident.breached_at_s is None:
        incident.breached_at_s = seconds
    session.add(incident)
    session.commit()
    return incident.id
