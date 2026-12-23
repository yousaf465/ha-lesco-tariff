import asyncio
import logging
from pathlib import Path
from time import monotonic
from urllib.parse import urljoin
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from homeassistant.helpers.entity import DeviceInfo
from .schedule_parse import key, PAGE, allowed, read_source, match

MAX = 12 * 1024 * 1024
LOG = logging.getLogger(__name__)

async def fetch(hass,url):
    session = async_get_clientsession(hass)
    async with asyncio.timeout(25):
        for _ in range(4):
            if not allowed(url):
                raise ValueError("Unexpected source")
            async with session.get(url,allow_redirects=False) as r:
                if r.status in (301,302,303,307,308):
                    url = urljoin(url,r.headers["Location"])
                    continue
                r.raise_for_status()
                buf = bytearray()
                async for block in r.content.iter_chunked(65536):
                    buf.extend(block)
                    if len(buf)>MAX:
                        raise ValueError("File too large")
                return bytes(buf), url
    raise ValueError("Redirect limit")

def manual(path):
    if path.is_file() and path.stat().st_size <= MAX:
        return read_source(path.read_bytes())[1]
    return []

async def index(hass):
    cache = hass.data.setdefault(DOMAIN+"_schedules", {})
    async with cache.setdefault("lock",asyncio.Lock()):
        if cache.get("until",0)>monotonic():
            return cache["result"]
        rows,issues,links = [],[],{}
        for page in (PAGE, PAGE.replace("www.",""), "https://www.lesco.gov.pk/"):
            try:
                links,table = await hass.async_add_executor_job(read_source,*await fetch(hass,page))
                rows.extend((page,"LESCO web table",p,s) for p,s in table)
                if links or table:
                    break
            except Exception as e:
                LOG.debug("Schedule page unavailable: %s",type(e).__name__)
        if not links and not rows:
            issues.append("No accessible public schedule links or tables")
        docs = []
        while links and len(docs) < 6:
            url = next(iter(links))
            label = links.pop(url)
            if url in docs or url == PAGE:
                continue
            docs.append(url)
            try:
                more,table = await hass.async_add_executor_job(read_source,*await fetch(hass,url))
                for target, title in more.items():
                    if target not in docs:
                        links.setdefault(target, title)
                if not table and not more:
                    raise ValueError("No readable rows")
                rows.extend((url,label,p,s) for p,s in table)
            except Exception as e:
                issues.append(f"{url} ({type(e).__name__})")
        online = bool(rows)
        try:
            local = await hass.async_add_executor_job(manual,Path(hass.config.path("lesco_schedule.pdf")))
            rows.extend(("lesco_schedule.pdf","Manual copy",p,s) for p,s in local)
        except Exception as e:
            issues.append("Local PDF unreadable: "+type(e).__name__)
        cache["result"] = (rows,issues,docs,dt_util.now().isoformat(),online)
        cache["until"] = monotonic()+900
        return cache["result"]

class Schedule(SensorEntity):
    _attr_icon = "mdi:calendar-clock"
    _attr_should_poll = True
    def __init__(self,entry,area,feeder):
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_unique_id = f"{entry.entry_id}_load_{key(area)}|{key(feeder)}"
        self._attr_name = "LESCO schedule "+" · ".join(filter(None, (area, feeder)))
        self.area,self.feeder = area,feeder
        self._attr_native_value = "Checking sources"

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_schedule_update_ha_state(True)

    async def async_update(self):
        rows,issues,docs,checked,online = await index(self.hass)
        hits = await self.hass.async_add_executor_job(match,rows,self.area,self.feeder)
        if hits:
            state = ("Candidate "+hits[0]["schedule"])[:245] if len(hits)==1 else f"{len(hits)} candidate rows"
        else:
            state = "No confirmed match" if rows else "Source unavailable"
        self._attr_native_value = state
        self._attr_extra_state_attributes = dict(area=self.area,feeder=self.feeder,
            checked=checked,source_page=PAGE,links=docs,online_rows_read=online,
            issues=issues,match_count=len(hits),matches=hits[:15],
            caution="Check feeder, document date and original row. Times are advisory.")
