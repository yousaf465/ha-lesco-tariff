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


def window(now: datetime) -> tuple[datetime, datetime]:
    if now.tzinfo is None:
        raise ValueError("Timezone-aware datetime required")
    local = now.astimezone(PKT)
    start = local.replace(hour=peak_start_hour(local.month), minute=0, second=0, microsecond=0)
    return start, start + timedelta(hours=4)


def snapshot(now: datetime, settings: dict, live: dict | None = None) -> dict:
    local = now.astimezone(PKT)
    start, end = window(now)
    peak = start <= local < end
    if local < start:
        change = start
    elif peak:
        change = end
    else:
        change, _ = window(local + timedelta(days=1))
    label, high, low = PROFILES[settings["profile"]]
    if live is not None and live.get("profile") == settings["profile"]:
        high, low = live["high"], live["low"]
    if settings.get("override_rates") or settings["profile"].startswith("custom_"):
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
        **estimate(settings, high, low, peak, local.date()),
    }
