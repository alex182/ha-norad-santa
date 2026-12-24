"""Base entity for NORAD Tracks Santa."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN
from .coordinator import NoradSantaCoordinator


class NoradSantaEntity(CoordinatorEntity[NoradSantaCoordinator]):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: NoradSantaCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="Santa",
            manufacturer="NORAD",
            model="Tracks Santa",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://www.noradsanta.org/",
        )
