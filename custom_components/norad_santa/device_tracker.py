"""Santa's live position as a device tracker (shows on the HA map)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import NoradSantaConfigEntry
from .entity import NoradSantaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NoradSantaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([SantaTracker(entry.runtime_data, "location")])


class SantaTracker(NoradSantaEntity, TrackerEntity):
    _attr_translation_key = "santa"
    _attr_name = None  # use the device name, "Santa"
    _attr_source_type = SourceType.GPS

    @property
    def latitude(self) -> float | None:
        return self.coordinator.data.snapshot.latitude

    @property
    def longitude(self) -> float | None:
        return self.coordinator.data.snapshot.longitude

    @property
    def location_accuracy(self) -> int:
        return 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.coordinator.data.snapshot
        return {
            "altitude": round(s.altitude) if s.altitude is not None else None,
            "speed_kmh": round(s.speed * 3.6) if s.speed is not None else None,
            "heading": round(s.heading) if s.heading is not None else None,
            "status": s.status,
            "last_stop": s.previous_stop,
            "next_stop": s.next_stop,
        }
