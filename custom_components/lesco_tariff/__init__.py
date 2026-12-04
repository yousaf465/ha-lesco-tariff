"""LESCO Electricity Tariff integration."""
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
import logging
from .tariff import snapshot

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    settings = {**entry.data, **entry.options}
    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="LESCO tariff", always_update=False)
    coordinator.async_set_updated_data(snapshot(dt_util.utcnow(), settings))
    entry.runtime_data = coordinator

    @callback
    def tick(now):
        coordinator.async_set_updated_data(snapshot(now, settings))

    entry.async_on_unload(async_track_utc_time_change(hass, tick, second=0))
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
