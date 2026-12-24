"""Config flow for NORAD Tracks Santa."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import NoradSantaClient, NoradSantaError
from .const import DOMAIN


class NoradSantaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            client = NoradSantaClient(async_get_clientsession(self.hass))
            try:
                await client.async_root(dt_util.utcnow())
            except NoradSantaError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(DOMAIN)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="NORAD Tracks Santa", data={})
        return self.async_show_form(step_id="user", errors=errors)
