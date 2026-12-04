"""Synthetic HTML fixtures: actual LESCO HTML has not been verified."""
import sys
import types
import unittest
from pathlib import Path
from datetime import date

package = sys.modules.setdefault("lesco_tariff", types.ModuleType("lesco_tariff"))
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "lesco_tariff")]
from lesco_tariff.live import parse, valid_record
from lesco_tariff.tariff import snapshot, PKT
from datetime import datetime

TODAY = date(2026, 12, 5)
HTML = """<h1>LESCO electricity tariffs</h1><p>Effective from 2026-11-01</p>
<table><tr><th>Tariff category</th><th>Peak rate PKR/kWh</th><th>Off-peak rate PKR/kWh</th></tr>
<tr><td>A-1 Residential TOU</td><td>48.25</td><td>35.50</td></tr></table>"""


class LiveTests(unittest.TestCase):
    def test_tou(self):
        record = parse(HTML, "a1_tou", TODAY)
        self.assertTrue(valid_record(record, "a1_tou", TODAY))
        self.assertEqual(record["high"], 48.25)
        self.assertEqual(snapshot(datetime(2026,12,5,18,tzinfo=PKT), {"profile":"a1_tou"}, record)["current_rate"],48.25)

    def test_old(self):
        with self.assertRaises(ValueError):
            parse(HTML.replace("2026-11-01","2023-07-26"), "a1_tou", TODAY)

    def test_future(self):
        with self.assertRaises(ValueError):
            parse(HTML.replace("2026-11-01","2027-01-01"), "a1_tou", TODAY)

    def test_ambiguous(self):
        with self.assertRaises(ValueError):
            parse(HTML + HTML, "a1_tou", TODAY)

    def test_unlabelled(self):
        with self.assertRaises(ValueError):
            parse(HTML.replace("Peak rate PKR/kWh","Fixed charge"), "a1_tou", TODAY)

    def test_wrong_category(self):
        with self.assertRaises(ValueError):
            parse(HTML, "a2_tou", TODAY)

    def test_missing_date(self):
        with self.assertRaises(ValueError):
            parse(HTML.replace("Effective from","Updated"), "a1_tou", TODAY)

    def test_manual(self):
        rec = parse(HTML, "a1_tou", TODAY)
        settings = {"profile":"a1_tou","override_rates":True,"peak_rate":55,"off_peak_rate":40}
        self.assertEqual(snapshot(datetime(2026,12,5,18,tzinfo=PKT), settings, rec)["current_rate"],55)

    def test_flat(self):
        html = HTML.replace("Peak rate PKR/kWh","Flat rate PKR/kWh").replace("A-1 Residential TOU","A-1 Protected 0–100 kWh")
        rec = parse(html, "a1_protected_100", TODAY)
        self.assertIsNone(rec["low"])
