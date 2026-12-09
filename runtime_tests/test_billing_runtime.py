"""Test actual Home Assistant entities and compatibility on a configured entry."""
import pytest
from datetime import datetime, timezone
from unittest.mock import patch
from pytest_homeassistant.common import MockConfigEntry
from custom_components.lesco_tariff.const import DOMAIN

@pytest.mark.asyncio
async def test_billing_estimate_entities(hass, enable_custom_integrations):
    entry = MockConfigEntry(domain=DOMAIN, title="LESCO", data={
        "profile":"a1_tou","auto_update":False,"billing_enabled":True,
        "sanctioned_kw":5,"mdi_kw":4,"peak_kwh":100,"off_peak_kwh":400})
    entry.add_to_hass(hass)
    with patch("custom_components.lesco_tariff.utcnow", return_value=datetime(2026,12,9,13,tzinfo=timezone.utc)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert float(hass.states.get("sensor.lesco_estimated_monthly_bill").state) == 28605.56
    assert float(hass.states.get("sensor.lesco_notified_ffca_rate").state) == 2.86
    assert float(hass.states.get("sensor.lesco_estimated_ffca_charge").state) == 1430
    assert float(hass.states.get("sensor.lesco_estimated_fca_charge").state) == 0
    assert float(hass.states.get("sensor.lesco_estimated_monthly_fixed_charge").state) == 2700
    assert float(hass.states.get("sensor.lesco_estimated_peak_rate_with_taxes").state) == 62.4692
    assert float(hass.states.get("sensor.lesco_peak_rate").state) == 46.85
    assert await hass.config_entries.async_unload(entry.entry_id)

@pytest.mark.asyncio
async def test_commercial_estimates(hass, enable_custom_integrations):
    entry = MockConfigEntry(domain=DOMAIN, title="LESCO", data={
        "profile":"a2_small","auto_update":False,"billing_enabled":True,
        "off_peak_kwh":100,"further_tax_pct":4})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.lesco_estimated_monthly_fixed_charge").state)==1000
    assert float(hass.states.get("sensor.lesco_estimated_further_tax").state)>0
    assert float(hass.states.get("sensor.lesco_estimated_income_tax").state)>0
    assert await hass.config_entries.async_unload(entry.entry_id)
