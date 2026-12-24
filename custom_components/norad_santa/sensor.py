"""Sensors for NORAD Tracks Santa."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength, UnitOfSpeed, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import NoradSantaConfigEntry, SantaData
from .czml import STATUSES
from .entity import NoradSantaEntity


@dataclass(frozen=True, kw_only=True)
class SantaSensorDescription(SensorEntityDescription):
    value_fn: Callable[[SantaData], Any]
    attrs_fn: Callable[[SantaData], dict[str, Any]] | None = None


def _remaining(d: SantaData) -> float | None:
    r = d.snapshot.remaining_seconds
    return round(r) if r is not None else None


def _round(v: float | None, n: int = 0) -> float | None:
    return None if v is None else round(v, n) if n else round(v)


def _iso(v: datetime | None) -> str | None:
    return v.isoformat() if v else None


def _arrival(d: SantaData) -> datetime | None:
    return d.nearest_stop.arrival if d.nearest_stop else None


def _next_arrival(d: SantaData) -> datetime | None:
    r = d.snapshot.remaining_seconds
    return d.snapshot.time + timedelta(seconds=r) if r is not None else None


SENSORS: tuple[SantaSensorDescription, ...] = (
    SantaSensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUSES,
        value_fn=lambda d: d.snapshot.status,
        attrs_fn=lambda d: {
            "takeoff": _iso(d.snapshot.trip_start),
            "landing": _iso(d.snapshot.trip_end),
        },
    ),
    SantaSensorDescription(
        key="presents_delivered",
        translation_key="presents_delivered",
        native_unit_of_measurement="presents",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.snapshot.presents,
        attrs_fn=lambda d: {
            "presents_per_second": round(d.snapshot.presents_rate, 1),
            "as_of": d.snapshot.time.isoformat(),
        },
    ),
    SantaSensorDescription(
        key="last_stop",
        translation_key="last_stop",
        value_fn=lambda d: d.snapshot.previous_stop,
    ),
    SantaSensorDescription(
        key="next_stop",
        translation_key="next_stop",
        value_fn=lambda d: d.snapshot.next_stop,
    ),
    SantaSensorDescription(
        key="time_to_next_stop",
        translation_key="time_to_next_stop",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=_remaining,
    ),
    SantaSensorDescription(
        key="next_stop_arrival",
        translation_key="next_stop_arrival",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_next_arrival,
    ),
    SantaSensorDescription(
        key="stops_visited",
        translation_key="stops_visited",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.snapshot.gift_stops_visited,
        attrs_fn=lambda d: {
            "total_gift_stops": d.total_gift_stops,
            "all_stops_visited": d.snapshot.stops_visited,
            "total_stops": d.total_stops,
        },
    ),
    SantaSensorDescription(
        key="distance_from_home",
        translation_key="distance_from_home",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: _round(d.distance_from_home, 1),
    ),
    SantaSensorDescription(
        key="speed",
        translation_key="speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: _round(d.snapshot.speed * 3.6) if d.snapshot.speed is not None else None,
    ),
    SantaSensorDescription(
        key="heading",
        translation_key="heading",
        native_unit_of_measurement="°",
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _round(d.snapshot.heading),
    ),
    SantaSensorDescription(
        key="arrival_estimate",
        translation_key="arrival_estimate",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_arrival,
        attrs_fn=lambda d: {
            "nearest_stop": d.nearest_stop.name if d.nearest_stop else None,
            "nearest_stop_distance_km": _round(d.nearest_stop_distance, 1),
            "nearest_stop_url": d.nearest_stop.url if d.nearest_stop else None,
        },
    ),
    SantaSensorDescription(
        key="preparations",
        translation_key="preparations",
        value_fn=lambda d: d.snapshot.preparations,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NoradSantaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(SantaSensor(coordinator, desc) for desc in SENSORS)


class SantaSensor(NoradSantaEntity, SensorEntity):
    entity_description: SantaSensorDescription

    def __init__(self, coordinator, description: SantaSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self.coordinator.data) if fn else None
