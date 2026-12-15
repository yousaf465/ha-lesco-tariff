"""Reviewed data validation, activation and no double charge."""
import sys, types, unittest, copy
import asyncio
import json
import threading
from unittest.mock import AsyncMock, patch
from pathlib import Path
from datetime import date, datetime
pkg=sys.modules.setdefault("lesco_tariff",types.ModuleType("lesco_tariff"))
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"lesco_tariff")]
from lesco_tariff.updates import validate_feed, active_records, notification_links, fetch_updates, decode_feed
from lesco_tariff.tariff import snapshot, PKT

class Updates(unittest.TestCase):
    def feed(self):
        return {"schema":1,"revision":2,"published":"2026-12-13","records":[
            {"kind":"qta","profiles":["a1_tou"],"start":"2027-01-01","end":"2027-03-01",
             "value":1.2,"source":"https://nepra.org.pk/example.pdf","order":"test only"},
            {"kind":"base","profiles":["a1_tou"],"start":"2027-01-01","end":None,
             "value":{"high":50,"low":40},"source":"https://nepra.org.pk/example.pdf","order":"test only"}]}
    def test_dates_and_profile(self):
        f=validate_feed(self.feed(),date(2026,12,13))
        self.assertEqual(active_records(f,"a1_tou",date(2026,12,31)),{})
        self.assertEqual(active_records(f,"a2_tou",date(2027,1,1)),{})
        rules=active_records(f,"a1_tou",date(2027,1,1))
        d=snapshot(datetime(2027,1,1,18,tzinfo=PKT),{"profile":"a1_tou","billing_enabled":True},rules=rules)
        self.assertEqual(d["peak_rate"],50)
        self.assertAlmostEqual(d["estimated_peak_rate"],(50+3.23+2.86+1.2)*1.18,places=4)
        self.assertNotIn("qta",active_records(f,"a1_tou",date(2027,3,1)))
    def test_bad_data(self):
        f=self.feed()
        for change in ({"value":float("nan")},{"source":"https://evil.example/a.pdf"},{"profiles":["unknown"]}):
            x=copy.deepcopy(f);x["records"][0].update(change)
            with self.assertRaises(ValueError): validate_feed(x,date(2026,12,13))
        x=copy.deepcopy(f);x["records"].append(x["records"][0])
        with self.assertRaises(ValueError): validate_feed(x,date(2026,12,13))
        x=copy.deepcopy(f);x["revision"]=1
        with self.assertRaises(ValueError): validate_feed(x,date(2026,12,13),f)
    def test_links(self):
        self.assertEqual(notification_links('<a href="/tariff/new.PDF">order</a><a href="https://evil.example/x.pdf">ignore</a>'),["https://nepra.org.pk/tariff/new.PDF"])
        with self.assertRaises(ValueError): notification_links("<html>error</html>")


class FetchUpdates(unittest.IsolatedAsyncioTestCase):
    async def test_parsing_runs_off_event_loop(self):
        today = date(2026, 12, 13)
        feed = Updates().feed()
        event_loop_thread = threading.get_ident()
        jobs = []

        async def executor(func, *args):
            def run():
                self.assertNotEqual(threading.get_ident(), event_loop_thread)
                return func(*args)
            jobs.append(func)
            return await asyncio.to_thread(run)

        hass = types.SimpleNamespace(async_add_executor_job=executor)
        html = '<a href="/tariff/new.PDF">order</a>'
        with patch("lesco_tariff.updates.download", new_callable=AsyncMock,
                   side_effect=[html, json.dumps(feed)]):
            result = await fetch_updates(hass, object(), today, None)
        self.assertEqual(jobs, [notification_links, decode_feed])
        self.assertEqual(result, {"links": ["https://nepra.org.pk/tariff/new.PDF"],
                                  "feed": feed})

    async def test_source_failures_remain_independent(self):
        hass = types.SimpleNamespace(async_add_executor_job=asyncio.to_thread)
        today = date(2026, 12, 13)
        feed = Updates().feed()
        with patch("lesco_tariff.updates.download", new_callable=AsyncMock,
                   side_effect=["<html>error</html>", json.dumps(feed)]):
            result = await fetch_updates(hass, object(), today, None)
        self.assertIn("nepra_error", result)
        self.assertEqual(result["feed"], feed)
        with patch("lesco_tariff.updates.download", new_callable=AsyncMock,
                   side_effect=['<a href="/tariff/new.PDF">order</a>', "{"]):
            result = await fetch_updates(hass, object(), today, None)
        self.assertIn("feed_error", result)
        self.assertEqual(result["links"], ["https://nepra.org.pk/tariff/new.PDF"])
