"""Pure-Python reader for the NORAD Tracks Santa CZML feed.

No Home Assistant imports here, so this module can be tested on its own.

Feed layout (reverse engineered from www.noradsanta.org/assets/map/TrackSantaStartup.js):

* ``https://route.noradsanta.org/Santa.js`` is JSONP: ``addRootCZMLData([...])``.
  Its ``document`` packet maps 15-minute time intervals to slice file names.
* Each slice (``https://route.noradsanta.org/<name>.js``) is JSONP:
  ``addCZMLData([...])`` holding packets:
    - ``Santa``: ``position.cartesianVelocity`` samples (ECEF metres, m/s),
      Hermite-interpolated.
    - ``route``: ``status``, ``presents``, ``previous``, ``next``,
      ``remainingTime``, ``preparations``, ``videos*``.
    - numbered stops: ``name``, ECEF ``position``, ``billboard.image``
      (gift/play/npole) and ``billboard.show`` whose start is the arrival time.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

UTC = timezone.utc
MIN_TIME = datetime(1, 1, 1, tzinfo=UTC)
MAX_TIME = datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)

_ISO = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?Z$"
)

STATUS_NOT_STARTED = "notstarted"
STATUS_PREPARING = "preparing"
STATUS_FLYING = "flying"
STATUS_STOPPED = "stopped"
STATUSES = [STATUS_NOT_STARTED, STATUS_PREPARING, STATUS_FLYING, STATUS_STOPPED]

RESERVED_IDS = {"document", "Santa", "route"}


# --------------------------------------------------------------------------- time


def parse_time(value: str) -> datetime:
    """Parse a CZML ISO-8601 time (handles year 0000, hour 24, >6 fraction digits)."""
    match = _ISO.match(value)
    if not match:
        raise ValueError(f"Unsupported CZML time: {value!r}")
    year, month, day, hour, minute, second = (int(g) for g in match.groups()[:6])
    if year == 0:
        return MIN_TIME
    micro = int(((match.group(7) or "") + "000000")[:6])
    extra = timedelta(0)
    if hour == 24:
        hour, extra = 0, timedelta(days=1)
    try:
        return datetime(year, month, day, hour, minute, second, micro, tzinfo=UTC) + extra
    except OverflowError:
        return MAX_TIME


def parse_interval(value: str) -> tuple[datetime, datetime]:
    start, end = value.split("/")
    return parse_time(start), parse_time(end)


# ----------------------------------------------------------------------- packets


def strip_jsonp(text: str) -> list[dict[str, Any]]:
    """Turn ``callback([...]);`` into the parsed JSON list."""
    text = text.lstrip("\ufeff")
    start, end = text.find("("), text.rfind(")")
    if start == -1 or end <= start:
        raise ValueError("Response is not JSONP")
    data = json.loads(text[start + 1 : end])
    if not isinstance(data, list):
        raise ValueError("CZML payload is not a list")
    return data


def _seconds(t: datetime, epoch: datetime) -> float:
    return (t - epoch).total_seconds()


def _linear(values: list[float], offset: float, stride: int = 2) -> list[float]:
    """Linear interpolation over a flat ``[t, v1..vn, t, v1..vn]`` list (clamped)."""
    times = values[0::stride]
    if offset <= times[0]:
        return values[1:stride]
    if offset >= times[-1]:
        return values[-(stride - 1) :]
    for i in range(len(times) - 1):
        t0, t1 = times[i], times[i + 1]
        if t0 <= offset <= t1:
            frac = 0.0 if t1 == t0 else (offset - t0) / (t1 - t0)
            a = values[i * stride + 1 : i * stride + stride]
            b = values[(i + 1) * stride + 1 : (i + 1) * stride + stride]
            return [x + (y - x) * frac for x, y in zip(a, b)]
    return values[-(stride - 1) :]


def _packet_value(item: dict[str, Any], t: datetime) -> Any:
    for key in ("string", "boolean", "array"):
        if key in item:
            return item[key]
    if "number" in item:
        number = item["number"]
        if isinstance(number, list):
            epoch = parse_time(item["epoch"]) if "epoch" in item else MIN_TIME
            return _linear(number, _seconds(t, epoch))[0]
        return number
    return None


def property_value(prop: Any, t: datetime) -> Any:
    """Value of a CZML property (single packet or list of interval packets) at ``t``."""
    if prop is None:
        return None
    if not isinstance(prop, (list, dict)):
        return prop
    for item in prop if isinstance(prop, list) else [prop]:
        interval = item.get("interval")
        if interval is not None:
            start, end = parse_interval(interval)
            if not start <= t < end:
                continue
        return _packet_value(item, t)
    return None


# ---------------------------------------------------------------------- geodesy

_A = 6378137.0
_F = 1 / 298.257223563
_B = _A * (1 - _F)
_E2 = _F * (2 - _F)
_EP2 = (_A * _A - _B * _B) / (_B * _B)


def ecef_to_geodetic(x: float, y: float, z: float) -> tuple[float, float, float]:
    """WGS84 ECEF metres -> (lat deg, lon deg, altitude m). Bowring's method."""
    p = math.hypot(x, y)
    lon = math.atan2(y, x)
    theta = math.atan2(z * _A, p * _B)
    lat = math.atan2(
        z + _EP2 * _B * math.sin(theta) ** 3, p - _E2 * _A * math.cos(theta) ** 3
    )
    sin_lat = math.sin(lat)
    alt = p * math.cos(lat) + z * sin_lat - _A * math.sqrt(1 - _E2 * sin_lat**2)
    return math.degrees(lat), math.degrees(lon), alt


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(h)))


def _hermite(
    p0: list[float], v0: list[float], p1: list[float], v1: list[float], h: float, s: float
) -> tuple[list[float], list[float]]:
    s2, s3 = s * s, s * s * s
    h00, h10, h01, h11 = 2 * s3 - 3 * s2 + 1, s3 - 2 * s2 + s, -2 * s3 + 3 * s2, s3 - s2
    d00, d10, d01, d11 = 6 * s2 - 6 * s, 3 * s2 - 4 * s + 1, -6 * s2 + 6 * s, 3 * s2 - 2 * s
    pos = [h00 * a + h10 * h * b + h01 * c + h11 * h * d for a, b, c, d in zip(p0, v0, p1, v1)]
    vel = [(d00 * a + d10 * h * b + d01 * c + d11 * h * d) / h for a, b, c, d in zip(p0, v0, p1, v1)]
    return pos, vel


def santa_state(position: dict[str, Any], t: datetime) -> tuple[list[float], list[float]] | None:
    """ECEF position and velocity of Santa at ``t`` from a CZML position packet."""
    if isinstance(position, list):
        position = next(
            (
                p
                for p in position
                if "interval" not in p
                or parse_interval(p["interval"])[0] <= t < parse_interval(p["interval"])[1]
            ),
            None,
        )
    if not position:
        return None
    epoch = parse_time(position["epoch"]) if "epoch" in position else MIN_TIME
    offset = _seconds(t, epoch)
    if "cartesianVelocity" in position:
        v = position["cartesianVelocity"]
        n = len(v) // 7
        samples = [(v[i * 7], v[i * 7 + 1 : i * 7 + 4], v[i * 7 + 4 : i * 7 + 7]) for i in range(n)]
        if offset <= samples[0][0]:
            return list(samples[0][1]), [0.0, 0.0, 0.0]
        if offset >= samples[-1][0]:
            return list(samples[-1][1]), [0.0, 0.0, 0.0]
        for (t0, p0, v0), (t1, p1, v1) in zip(samples, samples[1:]):
            if t0 <= offset <= t1:
                return _hermite(p0, v0, p1, v1, t1 - t0, (offset - t0) / (t1 - t0))
    if "cartesian" in position:
        c = position["cartesian"]
        if len(c) == 3:
            return list(c), [0.0, 0.0, 0.0]
        return _linear(c, offset, 4), [0.0, 0.0, 0.0]
    return None


def heading_and_speed(lat: float, lon: float, vel: list[float]) -> tuple[float | None, float]:
    """Compass heading (deg) and ground speed (m/s) from an ECEF velocity."""
    la, lo = math.radians(lat), math.radians(lon)
    vx, vy, vz = vel
    east = -math.sin(lo) * vx + math.cos(lo) * vy
    north = (
        -math.sin(la) * math.cos(lo) * vx - math.sin(la) * math.sin(lo) * vy + math.cos(la) * vz
    )
    speed = math.hypot(east, north)
    if speed < 1e-3:
        return None, 0.0
    return (math.degrees(math.atan2(east, north)) + 360) % 360, speed


# ------------------------------------------------------------------- data model


@dataclass(frozen=True)
class Stop:
    id: str
    name: str
    kind: str  # "gift", "video" or "north_pole"
    arrival: datetime
    latitude: float
    longitude: float
    url: str | None = None


@dataclass
class SantaSnapshot:
    time: datetime
    status: str | None
    presents: int | None
    presents_rate: float  # presents per second right now
    previous_stop: str | None
    next_stop: str | None
    remaining_seconds: float | None
    preparations: str | None
    latitude: float | None
    longitude: float | None
    altitude: float | None
    speed: float | None  # m/s
    heading: float | None
    stops_visited: int
    gift_stops_visited: int
    last_arrival: datetime | None
    trip_start: datetime | None
    trip_end: datetime | None
    document: str | None
    stops: list[Stop] = field(default_factory=list, repr=False)


def root_documents(root: list[dict[str, Any]]) -> list[tuple[datetime, datetime, str]]:
    for packet in root:
        if packet.get("id") == "document" and "document" in packet:
            return [
                (*parse_interval(item["interval"]), item["string"])
                for item in packet["document"]
            ]
    raise ValueError("Root CZML has no document list")


def document_for(root: list[dict[str, Any]], t: datetime) -> str | None:
    for start, end, name in root_documents(root):
        if start <= t < end:
            return name
    return None


def parse_stops(packets: list[dict[str, Any]]) -> list[Stop]:
    stops: list[Stop] = []
    kinds = {"gift.png": "gift", "play.png": "video", "npole.png": "north_pole"}
    for packet in packets:
        if packet.get("id") in RESERVED_IDS or "position" not in packet:
            continue
        cart = packet["position"].get("cartesian")
        billboard = packet.get("billboard") or {}
        show = billboard.get("show")
        if not cart or len(cart) != 3 or not isinstance(show, list):
            continue
        arrival = next(
            (parse_interval(s["interval"])[0] for s in show if s.get("boolean") and "interval" in s),
            None,
        )
        if arrival is None:
            continue
        lat, lon, _ = ecef_to_geodetic(*cart)
        url = (packet.get("url") or {}).get("string")
        stops.append(
            Stop(
                id=str(packet["id"]),
                name=packet.get("name") or str(packet["id"]),
                kind=kinds.get(billboard.get("image", ""), "other"),
                arrival=arrival,
                latitude=lat,
                longitude=lon,
                url=url,
            )
        )
    stops.sort(key=lambda s: s.arrival)
    return stops


def build_snapshot(
    packets: list[dict[str, Any]], t: datetime, document: str | None = None
) -> SantaSnapshot:
    by_id: dict[str, dict[str, Any]] = {}
    for packet in packets:
        by_id.setdefault(packet.get("id", ""), {}).update(packet)
    route = by_id.get("route", {})
    santa = by_id.get("Santa", {})

    status = property_value(route.get("status"), t)
    presents = property_value(route.get("presents"), t)
    later = property_value(route.get("presents"), t + timedelta(seconds=1))
    rate = max(0.0, later - presents) if presents is not None and later is not None else 0.0

    lat = lon = alt = speed = heading = None
    state = santa_state(santa["position"], t) if "position" in santa else None
    if state:
        pos, vel = state
        lat, lon, alt = ecef_to_geodetic(*pos)
        heading, speed = heading_and_speed(lat, lon, vel)

    trip_start = trip_end = None
    if "availability" in santa:
        trip_start, trip_end = parse_interval(santa["availability"])

    stops = parse_stops(packets)
    visited = [s for s in stops if s.arrival <= t]

    return SantaSnapshot(
        time=t,
        status=status,
        presents=int(presents) if presents is not None else None,
        presents_rate=rate,
        previous_stop=property_value(route.get("previous"), t),
        next_stop=property_value(route.get("next"), t),
        remaining_seconds=property_value(route.get("remainingTime"), t),
        preparations=property_value(route.get("preparations"), t),
        latitude=lat,
        longitude=lon,
        altitude=alt,
        speed=speed,
        heading=heading,
        stops_visited=len(visited),
        gift_stops_visited=sum(1 for s in visited if s.kind == "gift"),
        last_arrival=visited[-1].arrival if visited else None,
        trip_start=trip_start,
        trip_end=trip_end,
        document=document,
        stops=stops,
    )


def nearest_stop(stops: list[Stop], lat: float, lon: float) -> tuple[Stop, float] | None:
    """Closest gift stop to a point, with distance in km."""
    best: tuple[Stop, float] | None = None
    for stop in stops:
        if stop.kind != "gift":
            continue
        d = haversine_km(lat, lon, stop.latitude, stop.longitude)
        if best is None or d < best[1]:
            best = (stop, d)
    return best
