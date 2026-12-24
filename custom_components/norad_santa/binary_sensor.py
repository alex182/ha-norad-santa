"""Binary sensors for NORAD Tracks Santa."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import NoradSantaConfigEntry
from .czml import STATUS_FLYING
from .entity import NoradSantaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NoradSantaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([SantaFlyingSensor(entry.runtime_data, "in_flight")])


class SantaFlyingSensor(NoradSantaEntity, BinarySensorEntity):
    _attr_translation_key = "in_flight"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.snapshot.status == STATUS_FLYING
