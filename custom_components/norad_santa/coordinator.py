"""Data update coordinator for NORAD Tracks Santa."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import NoradSantaClient, NoradSantaError
from .const import DOMAIN, UPDATE_INTERVAL
from .czml import SantaSnapshot, Stop, haversine_km, nearest_stop

_LOGGER = logging.getLogger(__name__)

type NoradSantaConfigEntry = ConfigEntry[NoradSantaCoordinator]


@dataclass
class SantaData:
    snapshot: SantaSnapshot
    distance_from_home: float | None  # km
    nearest_stop: Stop | None
    nearest_stop_distance: float | None  # km
    total_stops: int
    total_gift_stops: int


class NoradSantaCoordinator(DataUpdateCoordinator[SantaData]):
    config_entry: NoradSantaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: NoradSantaConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = NoradSantaClient(async_get_clientsession(hass))

    async def _async_update_data(self) -> SantaData:
        now = dt_util.utcnow()
        try:
            snap = await self.client.async_snapshot(now)
            try:
                route = await self.client.async_full_route(now)
            except NoradSantaError as err:
                _LOGGER.debug("Full route unavailable: %s", err)
                route = []
        except NoradSantaError as err:
            raise UpdateFailed(str(err)) from err

        home_lat = self.hass.config.latitude
        home_lon = self.hass.config.longitude
        distance = None
        if snap.latitude is not None and snap.longitude is not None:
            distance = haversine_km(home_lat, home_lon, snap.latitude, snap.longitude)
        nearest = nearest_stop(route or snap.stops, home_lat, home_lon)
        all_stops = route or snap.stops
        return SantaData(
            snapshot=snap,
            distance_from_home=distance,
            nearest_stop=nearest[0] if nearest else None,
            nearest_stop_distance=nearest[1] if nearest else None,
            total_stops=len(all_stops),
            total_gift_stops=sum(1 for s in all_stops if s.kind == "gift"),
        )
