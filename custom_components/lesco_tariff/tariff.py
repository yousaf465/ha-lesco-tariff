"""Pure tariff calculations, independent of Home Assistant."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from .const import PROFILES
from .billing import estimate

PKT = ZoneInfo("Asia/Karachi")


def peak_start_hour(month: int) -> int:
    if month in (12, 1, 2):
        return 17
    if month in (6, 7, 8):
        return 19
    return 18


def window(now: datetime, hours=None) -> tuple[datetime, datetime]:
    if now.tzinfo is None:
        raise ValueError("Timezone-aware datetime required")
    local = now.astimezone(PKT)
    first, last = hours[local.month-1] if hours else (peak_start_hour(local.month), peak_start_hour(local.month)+4)
    start = local.replace(hour=first, minute=0, second=0, microsecond=0)
    return start, start + timedelta(hours=last-first)


def snapshot(now: datetime, settings: dict, live: dict | None = None, rules=None) -> dict:
    local = now.astimezone(PKT)
    rules = rules or {}
    hours = rules.get("peak_hours", {}).get("value")
    start, end = window(now, hours)
    peak = start <= local < end
    if local < start:
        change = start
    elif peak:
        change = end
    else:
        change, _ = window(local + timedelta(days=1), hours)
    label, high, low = PROFILES[settings["profile"]]
    if live is not None and live.get("profile") == settings["profile"]:
        high, low = live["high"], live["low"]
    reviewed_base = rules.get("base")
    if reviewed_base and (not live or reviewed_base["start"] >= live["effective_date"]):
        proposed = reviewed_base["value"]
        if min(proposed["high"], proposed["low"] if proposed["low"] is not None else proposed["high"]) + settings.get("adjustment",0) >= 0:
            high, low = proposed["high"], proposed["low"]
        else:
            reviewed_base = None
    else:
        reviewed_base = None
    if settings.get("override_rates") or settings["profile"].startswith("custom_"):
        reviewed_base = None
        high = settings["peak_rate"]
        if low is not None:
            low = settings["off_peak_rate"]
    adjustment = settings.get("adjustment", 0.0)
    base = high if peak or low is None else low
    return {
        "peak": peak,
        "period": "peak" if peak else "off_peak",
        "active_tariff": "flat" if low is None else ("peak" if peak else "off_peak"),
        "base_rate": base,
        "current_rate": round(base + adjustment, 4),
        "peak_rate": high if low is not None else None,
        "off_peak_rate": low,
        "flat_rate": high if low is None else None,
        "peak_start": start,
        "peak_end": end,
        "next_change": change,
        "profile": label,
        "review_due": local.date().isoformat() >= "2027-01-01",
        "manual_rates": settings.get("override_rates", False) or settings["profile"].startswith("custom_"),
        "reviewed_base_source": reviewed_base["source"] if reviewed_base else None,
        "reviewed_base_date": reviewed_base["start"] if reviewed_base else None,
        "reviewed_rule_sources": {key: row["source"] for key,row in rules.items()},
        "reviewed_ffca": rules.get("ffca") if settings.get("apply_reviewed_charges", True) else None,
        **estimate(settings, high, low, peak, local.date(), rules),
    }
