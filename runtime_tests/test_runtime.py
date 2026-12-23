"""Runtime tests against actual Home Assistant Core, with controlled HTTP responses."""
import asyncio
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.components import persistent_notification
from pytest_homeassistant.common import MockConfigEntry
from custom_components.lesco_tariff.const import DOMAIN

HTML = """<h1>LESCO electricity tariffs</h1><p>Effective from 2026-02-12</p>
<table><tr><th>Tariff category</th><th>Peak rate PKR/kWh</th><th>Off-peak rate PKR/kWh</th></tr>
<tr><td>A-1 Residential TOU</td><td>48.25</td><td>35.50</td></tr></table>"""

@pytest.fixture
def http():
    session = MagicMock()
    response = MagicMock(status=200, content_type="text/html", charset="utf-8")
    response.content.read = AsyncMock(return_value=HTML.encode())
    response.content.at_eof.return_value = True
    cm = session.get.return_value
    cm.__aenter__ = AsyncMock(return_value=response)
    cm.__aexit__ = AsyncMock(return_value=False)
    return session, response, cm

def state(hass, name):
    result = hass.states.get(name)
    assert result is not None, name
    return result.state

async def eventually(hass, predicate):
    for _ in range(100):
        await hass.async_block_till_done()
        if predicate():
            return
        await asyncio.sleep(.02)
    assert predicate()

@pytest.mark.asyncio
async def test_config_flow_and_manual_setup(hass, enable_custom_integrations):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] == FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {
        "profile":"a1_tou", "auto_update":False, "override_rates":True,
        "peak_rate":55.0, "off_peak_rate":40.0, "adjustment":0.0,
    })
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert state(hass, "sensor.lesco_tariff_data_source") == "manual"
    assert float(state(hass, "sensor.lesco_peak_rate")) == 55.0
    assert state(hass, "binary_sensor.lesco_using_stored_tariff") == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)

@pytest.mark.asyncio
async def test_live_fallback_recovery_and_reload(hass, enable_custom_integrations, http):
    session, response, cm = http
    entry = MockConfigEntry(domain=DOMAIN, title="LESCO", data={"profile":"a1_tou", "auto_update":True})
    entry.add_to_hass(hass)
    callbacks = []
    def capture_interval(hass, action, interval):
        assert interval.total_seconds() == 3600
        callbacks.append(action)
        return lambda: None
    clock = MagicMock(return_value=datetime.now(timezone.utc))
    def advance(days):
        clock.return_value += timedelta(days=days)
    with (
        patch("custom_components.lesco_tariff.utcnow", clock),
        patch("custom_components.lesco_tariff.fetch_updates", new_callable=AsyncMock, return_value={"links":[],"feed":{"schema":1,"revision":1,"published":"2026-02-12","records":[]}}),
        patch("custom_components.lesco_tariff.async_get_clientsession", return_value=session),
        patch("custom_components.lesco_tariff.async_track_time_interval", side_effect=capture_interval),
        patch.object(persistent_notification, "async_create", wraps=persistent_notification.async_create) as notify,
        patch.object(persistent_notification, "async_dismiss", wraps=persistent_notification.async_dismiss) as dismiss,
    ):
        # First start with the source unreachable and no cached data.
        cm.__aenter__.side_effect = OSError("simulated offline")
        assert await hass.config_entries.async_setup(entry.entry_id)
        await eventually(hass, lambda: entry.runtime_data.data["source_error"] != "None")
        assert state(hass, "sensor.lesco_tariff_data_source") == "bundled"
        assert state(hass, "binary_sensor.lesco_using_stored_tariff") == "on"
        assert float(state(hass, "sensor.lesco_peak_rate")) == 46.85
        assert notify.call_count >= 1
        # No request before the full day, even after reloading.
        assert session.get.call_count == 1
        clock.return_value += timedelta(hours=23)
        await callbacks[-1](clock.return_value)
        assert session.get.call_count == 1
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert session.get.call_count == 1
        assert state(hass, "sensor.lesco_tariff_data_source") == "bundled"
        clock.return_value += timedelta(hours=1)
        # Recover using a synthetic, explicitly dated tariff document.
        cm.__aenter__.side_effect = None
        await callbacks[-1](datetime.now(timezone.utc))
        await hass.async_block_till_done()
        assert state(hass, "sensor.lesco_tariff_data_source") == "live"
        assert float(state(hass, "sensor.lesco_peak_rate")) == 48.25
        assert state(hass, "binary_sensor.lesco_using_stored_tariff") == "off"
        assert dismiss.call_count >= 1
        # Cache survives unloading and reloading with the source offline.
        cm.__aenter__.side_effect = OSError("simulated offline again")
        advance(1)
        await callbacks[-1](datetime.now(timezone.utc))
        await hass.async_block_till_done()
        assert state(hass, "sensor.lesco_tariff_data_source") == "cached"
        assert float(state(hass, "sensor.lesco_peak_rate")) == 48.25
        assert state(hass, "binary_sensor.lesco_using_stored_tariff") == "on"
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await eventually(hass, lambda: entry.runtime_data.data["source_error"] != "None")
        assert state(hass, "sensor.lesco_tariff_data_source") == "cached"
        assert float(state(hass, "sensor.lesco_peak_rate")) == 48.25
        assert session.get.call_count == 3
        # Unrecognized HTML cannot overwrite the previously saved rate.
        advance(1)
        cm.__aenter__.side_effect = None
        response.content.read.return_value = b"<html>unrecognized data</html>"
        await callbacks[-1](datetime.now(timezone.utc))
        await hass.async_block_till_done()
        assert state(hass, "sensor.lesco_tariff_data_source") == "cached"
        assert float(state(hass, "sensor.lesco_peak_rate")) == 48.25
        assert await hass.config_entries.async_unload(entry.entry_id)

@pytest.mark.asyncio
async def test_reviewed_feed_applies_when_lesco_offline(hass, enable_custom_integrations, http):
    session, _, cm = http
    cm.__aenter__.side_effect = OSError("LESCO unavailable")
    entry = MockConfigEntry(domain=DOMAIN, title="LESCO", data={
        "profile":"a1_tou","auto_update":True,"billing_enabled":True})
    entry.add_to_hass(hass)
    feed = {"schema":1,"revision":2,"published":"2026-12-13","records":[
        {"kind":"base","profiles":["a1_tou"],"start":"2026-12-13","end":None,
         "value":{"high":50,"low":40},"source":"https://nepra.org.pk/example.pdf","order":"test only"},
        {"kind":"qta","profiles":["a1_tou"],"start":"2026-12-13","end":"2027-03-01",
         "value":1.2,"source":"https://nepra.org.pk/example.pdf","order":"test only"}]}
    with (
        patch("custom_components.lesco_tariff.utcnow", return_value=datetime(2026,12,13,13,tzinfo=timezone.utc)),
        patch("custom_components.lesco_tariff.async_get_clientsession", return_value=session),
        patch("custom_components.lesco_tariff.fetch_updates", new_callable=AsyncMock,
              return_value={"feed":feed,"links":[]}) as updates,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await eventually(hass, lambda: entry.runtime_data.data["source_error"] != "None")
        assert float(state(hass,"sensor.lesco_peak_rate")) == 50
        assert state(hass,"sensor.lesco_tariff_data_source") == "reviewed"
        assert float(state(hass,"sensor.lesco_estimated_peak_rate_with_taxes")) == round((50+3.23+2.86+1.2)*1.18,4)
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert updates.call_count == 1
        assert float(state(hass,"sensor.lesco_peak_rate")) == 50
        assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.asyncio
async def test_lahore_schedule(hass, enable_custom_integrations):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    page = "https://www.lesco.gov.pk/LoadSheddingShutdownSchedule"
    table = b"<tr><td>Cantt 0800-0900</td></tr><tr><td>Walton 12345 NIL</td></tr>"
    with patch("custom_components.lesco_tariff.load_schedule.fetch", new=AsyncMock(return_value=(table, page))) as fetch:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {
            "profile":"a1_tou", "auto_update":False, "override_rates":False,
            "peak_rate":55.0, "off_peak_rate":40.0, "adjustment":0.0,
            "schedule_areas":["Cantt", "Walton | 12345"],
        })
        assert result["type"] == FlowResultType.CREATE_ENTRY
        def states():
            return {s.state for s in hass.states.async_all("sensor") if "source_page" in s.attributes}
        await eventually(hass, lambda: states() == {"Candidate 08:00–09:00", "Candidate NIL"})
        fetch.assert_awaited_once()
        assert await hass.config_entries.async_unload(result["result"].entry_id)
