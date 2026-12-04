"""LESCO Electricity Tariff integration with persistent fallback."""
import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval, async_track_utc_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from .const import DOMAIN, SOURCE, SCHEDULE_DATE
from .live import URL, MAX_BYTES, parse, valid_record
from .tariff import PKT, snapshot

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    settings = {**entry.data, **entry.options}
    profile = settings["profile"]
    manual = settings.get("override_rates") or profile.startswith("custom_")
    enabled = settings.get("auto_update", True) and not manual
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    notification_id = f"{DOMAIN}_{entry.entry_id}_fallback"
    cache = {}
    try:
        loaded = await store.async_load()
        if isinstance(loaded, dict):
            cache = loaded
    except Exception:
        _LOGGER.exception("Unable to read stored LESCO tariffs; using bundled rates")
    record = cache.get(profile)
    today = lambda: dt_util.utcnow().astimezone(PKT).date()
    if not valid_record(record, profile, today()):
        record = None
    status = "manual" if manual else ("cached" if record else "bundled")
    error = None
    last_attempt = None
    lock = asyncio.Lock()
    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="LESCO tariff", always_update=False)
    entry.runtime_data = coordinator

    @callback
    def tick(now):
        nonlocal record, status, error
        # Negative manual adjustment must not make a new live price invalid.
        live = record if not manual else None
        data = snapshot(now, settings, live)
        data.update({
            "data_source": status,
            "last_attempt": last_attempt,
            "last_success": dt_util.parse_datetime(record["fetched_at"]) if record and record.get("fetched_at") else None,
            "effective_date": record["effective_date"] if live else SCHEDULE_DATE,
            "source_error": error or "None",
            "using_stored": not manual and status in ("cached", "bundled"),
            "source_url": URL if live else SOURCE,
        })
        coordinator.async_set_updated_data(data)

    async def refresh(_now=None):
        nonlocal record, status, error, last_attempt
        if not enabled or lock.locked():
            return
        async with lock:
            last_attempt = dt_util.utcnow()
            try:
                session = async_get_clientsession(hass)
                async with session.get(URL, timeout=aiohttp.ClientTimeout(total=25), allow_redirects=False) as response:
                    if response.status != 200:
                        raise ValueError(f"LESCO returned HTTP {response.status}")
                    if response.content_type not in ("text/html", "application/xhtml+xml"):
                        raise ValueError("Unsupported tariff document format")
                    body = await response.content.read(MAX_BYTES + 1)
                    # Stream reads can return short chunks; read until EOF.
                    while not response.content.at_eof() and len(body) <= MAX_BYTES:
                        body += await response.content.read(min(65536, MAX_BYTES + 1 - len(body)))
                    if len(body) > MAX_BYTES:
                        raise ValueError("LESCO page exceeds size limit")
                    html = body.decode(response.charset or "utf-8", errors="replace")
                candidate = await hass.async_add_executor_job(parse, html, profile, today())
                if record and candidate["effective_date"] < record["effective_date"]:
                    raise ValueError("LESCO tariff older than the stored version")
                if record and candidate["effective_date"] == record["effective_date"] and any(candidate[k] != record[k] for k in ("high", "low")):
                    raise ValueError("Conflicting prices with the same effective date")
                if min(candidate["high"], candidate["low"] if candidate["low"] is not None else candidate["high"]) + settings.get("adjustment", 0) < 0:
                    raise ValueError("New tariff conflicts with configured adjustment")
                candidate["fetched_at"] = dt_util.utcnow().isoformat()
                updated = {**cache, profile: candidate}
                await store.async_save(updated)
                cache.update(updated)
                record = candidate
                status, error = "live", None
                persistent_notification.async_dismiss(hass, notification_id)
            except Exception as exc:
                status = "cached" if record else "bundled"
                error = str(exc)[:240] or type(exc).__name__
                persistent_notification.async_create(
                    hass, f"LESCO tariff update failed: {error}. Using {status} rates "
                    f"(effective {record['effective_date'] if record else SCHEDULE_DATE}). "
                    "Energy pricing and seasonal peak hours continue. Retrying every six hours.",
                    title="LESCO: using stored tariff", notification_id=notification_id)
                _LOGGER.warning("LESCO refresh failed; using %s rates: %s", status, error)
            tick(dt_util.utcnow())

    # Ignore incompatible cached rates after a user adjustment changes.
    if record and min(record["high"], record["low"] if record["low"] is not None else record["high"]) + settings.get("adjustment", 0) < 0:
        record = None
        status = "manual" if manual else "bundled"
    tick(dt_util.utcnow())
    entry.async_on_unload(async_track_utc_time_change(hass, tick, second=0))
    if enabled:
        entry.async_on_unload(async_track_time_interval(hass, refresh, timedelta(hours=6)))
        entry.async_create_background_task(hass, refresh(), "LESCO startup refresh")
    else:
        persistent_notification.async_dismiss(hass, notification_id)
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass, entry):
    persistent_notification.async_dismiss(hass, f"{DOMAIN}_{entry.entry_id}_fallback")
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
