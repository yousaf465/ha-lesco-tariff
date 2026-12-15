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
from .updates import fetch_updates, validate_feed, active_records, NEPRA_URL

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
REFRESH_INTERVAL = timedelta(days=1)
REFRESH_META = "_refresh"
# Keep the clock injectable for runtime tests.
utcnow = dt_util.utcnow


def parse_timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        stamp = dt_util.parse_datetime(value)
        return stamp if stamp and stamp.tzinfo else None
    except (ValueError, TypeError):
        return None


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
    today = lambda: utcnow().astimezone(PKT).date()
    if not valid_record(record, profile, today()):
        record = None
    status = "manual" if manual else ("cached" if record else "bundled")
    meta = cache.get(REFRESH_META, {})
    if not isinstance(meta, dict):
        meta = {}
    last_attempt = parse_timestamp(meta.get("attempted_at"))
    # Migrate existing successful downloads without fetching prematurely.
    if last_attempt is None:
        dates = [parse_timestamp(v.get("fetched_at")) for k, v in cache.items()
                 if k != REFRESH_META and isinstance(v, dict)]
        last_attempt = max((d for d in dates if d is not None), default=None)
    error = meta.get("error") if enabled and meta.get("profile") == profile else None
    if not isinstance(error, str):
        error = None
    if enabled and record and not error and meta.get("profile") == profile and meta.get("success"):
        status = "live"
    feed = cache.get("_verified_feed")
    try:
        if feed is not None:
            feed = await hass.async_add_executor_job(validate_feed, feed, today())
    except (ValueError, TypeError, KeyError):
        feed = None
    links = cache.get("_nepra_links")
    if not isinstance(links, list) or not all(isinstance(x,str) for x in links):
        links = None
    update_status = cache.get("_update_status", {})
    if not isinstance(update_status, dict):
        update_status = {}
    lock = asyncio.Lock()
    coordinator = DataUpdateCoordinator(hass, _LOGGER, name="LESCO tariff", always_update=False)
    entry.runtime_data = coordinator

    @callback
    def tick(now):
        nonlocal record, status, error
        # Negative manual adjustment must not make a new live price invalid.
        live = record if not manual else None
        rules = active_records(feed, profile, now.astimezone(PKT).date()) if enabled else {}
        data = snapshot(now, settings, live, rules)
        data.update({
            "data_source": "reviewed" if data.get("reviewed_base_source") else status,
            "last_attempt": last_attempt,
            "next_tariff_check": (last_attempt + REFRESH_INTERVAL if last_attempt else utcnow()) if enabled else None,
            "last_success": dt_util.parse_datetime(record["fetched_at"]) if record and record.get("fetched_at") else None,
            "effective_date": data.get("reviewed_base_date") or (record["effective_date"] if live else SCHEDULE_DATE),
            "source_error": error or "None",
            "using_stored": not manual and (status in ("cached", "bundled") or bool(data.get("reviewed_base_source") and update_status.get("feed") != "checked")),
            "source_url": data.get("reviewed_base_source") or (URL if live else SOURCE),
            "reviewed_feed_revision": feed["revision"] if feed else None,
            "nepra_check_status": update_status.get("nepra", "not checked"),
            "reviewed_feed_status": update_status.get("feed", "not checked"),
        })
        coordinator.async_set_updated_data(data)

    async def refresh(_now=None):
        nonlocal record, status, error, last_attempt, feed, links, update_status
        if not enabled or lock.locked():
            return
        async with lock:
            now = utcnow()
            if last_attempt is not None and now < last_attempt + REFRESH_INTERVAL:
                return
            last_attempt = now
            try:
                # Persist before touching the network: restart/reload cannot bypass the limit.
                pending = {**cache, REFRESH_META: {"attempted_at": now.isoformat(),
                           "profile": profile, "success": False,
                           "error": "Previous tariff check did not complete"}}
                await store.async_save(pending)
                cache.update(pending)
                session = async_get_clientsession(hass)
                result = await fetch_updates(hass, session, today(), feed)
                new_feed = result.get("feed", feed)
                new_links = result.get("links", links)
                new_status = {"nepra": result.get("nepra_error", "checked"),
                              "feed": result.get("feed_error", "checked")}
                new_cache = {**cache, "_verified_feed":new_feed, "_nepra_links":new_links,
                             "_update_status":new_status}
                await store.async_save(new_cache)
                cache.update(new_cache)
                previous_revision = feed["revision"] if feed else None
                if new_feed and previous_revision != new_feed["revision"] and new_feed["records"]:
                    persistent_notification.async_create(
                        hass, f"Reviewed tariff data revision {new_feed['revision']} downloaded. "
                        "Applicable records are applied automatically on their effective dates. "
                        "Review the official source references in the integration.",
                        title="LESCO: tariff data updated", notification_id=notification_id+"_feed_update")
                if links is not None and new_links is not None and set(new_links)-set(links):
                    added = sorted(set(new_links)-set(links))
                    persistent_notification.async_create(
                        hass, "New NEPRA PDF links detected; these require review before "
                        "unsupported tariff changes are applied.\\n\\n" + "\\n".join(added[:10]),
                        title="LESCO: NEPRA notifications changed", notification_id=notification_id+"_nepra")
                feed, links, update_status = new_feed, new_links, new_status
                if "nepra_error" in result or "feed_error" in result:
                    persistent_notification.async_create(
                        hass, f"NEPRA: {new_status['nepra']}; reviewed tariff feed: {new_status['feed']}. "
                        "Last validated data retained; retry tomorrow.",
                        title="LESCO: daily source check incomplete", notification_id=notification_id+"_sources")
                else:
                    persistent_notification.async_dismiss(hass, notification_id+"_sources")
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
                candidate["fetched_at"] = utcnow().isoformat()
                updated = {**cache, profile: candidate, REFRESH_META: {
                    "attempted_at": last_attempt.isoformat(), "profile": profile,
                    "success": True, "error": None}}
                await store.async_save(updated)
                cache.update(updated)
                record = candidate
                status, error = "live", None
                persistent_notification.async_dismiss(hass, notification_id)
            except Exception as exc:
                status = "cached" if record else "bundled"
                error = str(exc)[:240] or type(exc).__name__
                failure = {**cache, REFRESH_META: {"attempted_at": last_attempt.isoformat(),
                           "profile": profile, "success": False, "error": error}}
                try:
                    await store.async_save(failure)
                    cache.update(failure)
                except Exception:
                    _LOGGER.exception("Unable to persist LESCO retry metadata")
                persistent_notification.async_create(
                    hass, f"LESCO tariff update failed: {error}. Using {status} rates "
                    f"(effective {record['effective_date'] if record else SCHEDULE_DATE}). "
                    "Energy pricing and seasonal peak hours continue. Next retry is due in 24 hours.",
                    title="LESCO: using stored tariff", notification_id=notification_id)
                _LOGGER.warning("LESCO refresh failed; using %s rates: %s", status, error)
            tick(utcnow())

    # Ignore incompatible cached rates after a user adjustment changes.
    if record and min(record["high"], record["low"] if record["low"] is not None else record["high"]) + settings.get("adjustment", 0) < 0:
        record = None
        status = "manual" if manual else "bundled"
    tick(utcnow())
    entry.async_on_unload(async_track_utc_time_change(hass, tick, second=0))
    if enabled:
        if error and last_attempt is not None and utcnow() < last_attempt + REFRESH_INTERVAL:
            persistent_notification.async_create(
                hass, f"Using {status} tariff rates. Previous update failed: {error}. "
                f"Next check due {last_attempt + REFRESH_INTERVAL:%Y-%m-%d %H:%M UTC}.",
                title="LESCO: using stored tariff", notification_id=notification_id)
        # Hourly local due-time check; HTTP is gated to one attempt per 24 hours.
        entry.async_on_unload(async_track_time_interval(hass, refresh, timedelta(hours=1)))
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
    for suffix in ("_feed_update", "_nepra", "_sources"):
        persistent_notification.async_dismiss(hass, f"{DOMAIN}_{entry.entry_id}_fallback"+suffix)
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
