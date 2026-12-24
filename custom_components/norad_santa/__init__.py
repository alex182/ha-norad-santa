"""The NORAD Tracks Santa integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .coordinator import NoradSantaConfigEntry, NoradSantaCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.DEVICE_TRACKER, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

STATIC_URL = f"/{DOMAIN}_static"
STATIC_DIR = Path(__file__).parent / "www"
CARD_FILE = "norad-santa-cards.js"


async def _card_url(hass: HomeAssistant) -> str:
    # The version in the URL makes browsers load the new file after an update.
    integration = await async_get_integration(hass, DOMAIN)
    return f"{STATIC_URL}/{CARD_FILE}?v={integration.version}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the bundled dashboard cards."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(STATIC_DIR), False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: NoradSantaConfigEntry) -> bool:
    coordinator = NoradSantaCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    add_extra_js_url(hass, await _card_url(hass))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: NoradSantaConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        remove_extra_js_url(hass, await _card_url(hass))
    return unloaded
