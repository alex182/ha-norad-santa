from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.norad_santa.const import DOMAIN, ROUTE_BASE_URL

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def feed(aioclient_mock):
    for name in ("Santa", "1fiwwz", "jpdjn3", "523jmq"):
        aioclient_mock.get(
            f"{ROUTE_BASE_URL}{name}.js", text=(FIX / f"{name}.js").read_text()
        )
    return aioclient_mock


@pytest.mark.freeze_time("2026-12-24T14:12:30+00:00")
async def test_setup_flying(hass: HomeAssistant, feed) -> None:
    hass.config.latitude, hass.config.longitude = 35.68, 139.69  # Tokyo
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    tracker = hass.states.get("device_tracker.santa")
    assert tracker is not None
    assert 35 < tracker.attributes["latitude"] < 37
    assert hass.states.get("binary_sensor.santa_in_flight").state == "on"
    assert hass.states.get("sensor.santa_status").state == "flying"
    assert hass.states.get("sensor.santa_last_stop").state == "Tokyo, Japan"
    assert hass.states.get("sensor.santa_next_stop").state == "Kanazawa, Japan"
    assert int(hass.states.get("sensor.santa_presents_delivered").state) > 10**9
    assert float(hass.states.get("sensor.santa_distance_from_home").state) < 300
    eta = hass.states.get("sensor.santa_estimated_arrival_near_home")
    assert eta.attributes["nearest_stop"] == "Tokyo, Japan"
    assert eta.state.startswith("2026-12-24T14:12")
    stops = hass.states.get("sensor.santa_stops_visited")
    assert stops.attributes["total_gift_stops"] == 521

    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.freeze_time("2026-12-24T05:00:00+00:00")
async def test_config_flow(hass: HomeAssistant, feed) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.santa_status").state == "notstarted"


async def test_config_flow_cannot_connect(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{ROUTE_BASE_URL}Santa.js", status=404)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.freeze_time("2026-12-24T14:12:30+00:00")
async def test_cards_served_and_loaded(hass: HomeAssistant, feed, hass_client) -> None:
    from homeassistant.components.frontend import DATA_EXTRA_JS_URL_ES5, DATA_EXTRA_MODULE_URL  # noqa: F401
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_client()
    resp = await client.get("/norad_santa_static/norad-santa-cards.js")
    assert resp.status == 200
    assert "norad-santa-card" in await resp.text()

    urls = hass.data[DATA_EXTRA_MODULE_URL].urls
    assert any(u.startswith("/norad_santa_static/norad-santa-cards.js?v=") for u in urls)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not any("norad-santa-cards" in u for u in hass.data[DATA_EXTRA_MODULE_URL].urls)
