"""Daily official notification discovery and reviewed, data-only tariff updates.

Official PDF links are discovered, never interpreted as price values. The reviewed
JSON feed is trusted as repository-maintainer data, not as a government endpoint.
No remote code or arbitrary expressions are executed.
"""
import json
import math
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from .const import PROFILES, SCHEDULE_DATE

NEPRA_URL = "https://nepra.org.pk/tariff/Distribution%20LESCO.php"
FEED_URL = "https://raw.githubusercontent.com/yousaf465/ha-lesco-tariff/main/data/tariff_updates.json"
LIMIT = 2_000_000
BUNDLED_REVISION = 1
PCT = {"gst_pct", "duty_pct", "further_tax_pct", "extra_tax_pct", "retailer_tax_pct"}
RATES = {"fc_per_kwh", "duty_per_kwh", "fixed_per_kw", "fixed_per_month", "minimum_bill"}
ADJUSTMENTS = {"ffca", "fca", "qta"}
KINDS = PCT | RATES | ADJUSTMENTS | {"base", "peak_hours", "demand_basis"}
OFFICIAL_HOSTS = {"nepra.org.pk", "www.nepra.org.pk", "lesco.gov.pk", "www.lesco.gov.pk",
                  "fbr.gov.pk", "www.fbr.gov.pk", "power.gov.pk", "www.power.gov.pk"}

def number(v, lo, hi):
    return type(v) in (int, float) and math.isfinite(v) and lo <= v <= hi

def official(url):
    if not isinstance(url, str) or len(url) > 2048:
        return False
    u = urlsplit(url)
    return u.scheme == "https" and u.netloc.lower() in OFFICIAL_HOSTS and bool(u.path)

def valid_value(kind, value, profiles):
    if kind in PCT:
        return number(value, 0, 100)
    if kind in RATES:
        return number(value, 0, 1000000 if kind.startswith("fixed") or kind == "minimum_bill" else 200)
    if kind in ADJUSTMENTS:
        return number(value, -100, 100)
    if kind == "demand_basis":
        return value in ("none", "sanctioned", "half_mdi", "quarter_mdi", "mdi")
    if kind == "base":
        return (isinstance(value, dict) and set(value) == {"high", "low"}
                and number(value["high"], .01, 200)
                and all((value["low"] is None if PROFILES[k][2] is None
                         else number(value["low"], .01, 200)) for k in profiles))
    if kind == "peak_hours":
        return (isinstance(value, list) and len(value) == 12
                and all(isinstance(pair, list) and len(pair) == 2
                        and all(type(n) is int for n in pair)
                        and 0 <= pair[0] < pair[1] <= 24 for pair in value))
    return False

def validate_feed(feed, today, previous=None):
    if not isinstance(feed, dict) or set(feed) != {"schema", "revision", "published", "records"}:
        raise ValueError("Unsupported tariff feed structure")
    if type(feed["schema"]) is not int or feed["schema"] != 1:
        raise ValueError("Unsupported tariff feed schema")
    if type(feed["revision"]) is not int or feed["revision"] < BUNDLED_REVISION:
        raise ValueError("Invalid tariff feed revision")
    published = date.fromisoformat(feed["published"])
    if feed["published"] != published.isoformat():
        raise ValueError("Publication date must be ISO YYYY-MM-DD")
    if not date.fromisoformat(SCHEDULE_DATE) <= published <= today:
        raise ValueError("Invalid tariff feed publication date")
    if previous and (feed["revision"] < previous["revision"] or
                     (feed["revision"] == previous["revision"] and feed != previous) or
                     published < date.fromisoformat(previous["published"])):
        raise ValueError("Stale or conflicting tariff feed")
    rows = feed["records"]
    if not isinstance(rows, list) or len(rows) > 3000:
        raise ValueError("Invalid tariff feed records")
    spans = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"kind","profiles","start","end","value","source","order"}:
            raise ValueError("Invalid tariff record")
        kind, profiles = row["kind"], row["profiles"]
        if (not isinstance(kind, str) or kind not in KINDS or not isinstance(profiles, list)
                or not profiles or any(not isinstance(k,str) or k not in PROFILES for k in profiles)
                or len(set(profiles)) != len(profiles)):
            raise ValueError("Unknown tariff kind or profile")
        start = date.fromisoformat(row["start"])
        end = date.fromisoformat(row["end"]) if row["end"] is not None else date.max
        if (row["start"] != start.isoformat() or (row["end"] is not None and row["end"] != end.isoformat())
                or start < date.fromisoformat(SCHEDULE_DATE) or end <= start
                or start > today + timedelta(days=730)
                or (kind in ADJUSTMENTS and row["end"] is None)):
            raise ValueError("Invalid tariff effective period")
        if not official(row["source"]) or not isinstance(row["order"],str) or not 1 <= len(row["order"]) <= 200:
            raise ValueError("Official source and order required")
        if not valid_value(kind,row["value"],profiles):
            raise ValueError("Invalid tariff value")
        for profile in profiles:
            key = (kind,profile)
            spans.setdefault(key,[]).append((start,end))
    for intervals in spans.values():
        intervals.sort()
        if any(a[1] > b[0] for a,b in zip(intervals,intervals[1:])):
            raise ValueError("Overlapping tariff periods")
    return feed

def active_records(feed, profile, day):
    return {row["kind"]:row for row in (feed or {}).get("records",[])
            if profile in row["profiles"] and row["start"] <= day.isoformat()
            and (row["end"] is None or day.isoformat() < row["end"])}

class NotificationLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if href:
            url = urljoin(NEPRA_URL, href).split("#",1)[0]
            if official(url) and urlsplit(url).path.lower().endswith(".pdf"):
                self.links.add(url)

def notification_links(html):
    parser = NotificationLinks()
    parser.feed(html)
    parser.close()
    if not parser.links:
        raise ValueError("NEPRA notification list unavailable or unsupported")
    return sorted(parser.links)

async def download(session, url, types):
    import aiohttp
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=25), allow_redirects=False) as response:
        if response.status != 200 or response.content_type not in types:
            raise ValueError(f"HTTP {response.status} or unsupported content type")
        body = await response.content.read(LIMIT + 1)
        while not response.content.at_eof() and len(body) <= LIMIT:
            body += await response.content.read(min(65536,LIMIT+1-len(body)))
        if len(body) > LIMIT:
            raise ValueError("Tariff response exceeds size limit")
        return body.decode(response.charset or "utf-8", errors="strict")

def decode_feed(raw, today, previous):
    """Decode and validate reviewed data together in an executor job."""
    return validate_feed(json.loads(raw), today, previous)


async def fetch_updates(hass, session, today, previous):
    result = {}
    try:
        html = await download(session, NEPRA_URL, ("text/html","application/xhtml+xml"))
        result["links"] = await hass.async_add_executor_job(notification_links, html)
    except Exception as exc:
        result["nepra_error"] = str(exc)[:200] or type(exc).__name__
    try:
        raw = await download(session, FEED_URL, ("application/json","text/plain","application/octet-stream"))
        result["feed"] = await hass.async_add_executor_job(decode_feed, raw, today, previous)
    except Exception as exc:
        result["feed_error"] = str(exc)[:200] or type(exc).__name__
    return result
