"""Verified FFCA period, double-charge prevention and consumer overrides."""
import sys, types, unittest
from pathlib import Path
from datetime import date, datetime
pkg = sys.modules.setdefault("lesco_tariff", types.ModuleType("lesco_tariff"))
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "lesco_tariff")]
from lesco_tariff.adjustments import fuel_adjustment
from lesco_tariff.billing import estimate
from lesco_tariff.tariff import PKT, snapshot
from lesco_tariff.const import PROFILES

class FFCATests(unittest.TestCase):
    def test_dates(self):
        for day in (date(2026,12,1), date(2027,1,1), date(2027,2,28)):
            self.assertEqual(fuel_adjustment(day),(True,2.86))
        for day in (date(2026,11,30),date(2027,3,1),date(2027,12,1)):
            self.assertEqual(fuel_adjustment(day),(False,0.0))

    def test_bill_and_no_double_count(self):
        settings = dict(profile="a1_tou",billing_enabled=True,sanctioned_kw=5,
                        mdi_kw=4,peak_kwh=100,off_peak_kwh=400,
                        fca_per_kwh=2.41,fca_kwh=300)
        d = estimate(settings,46.85,34.53,True,date(2026,12,9))
        self.assertEqual(d["estimated_fca_charge"],0)
        self.assertEqual(d["estimated_ffca_charge"],1430)
        self.assertEqual(d["estimated_current_rate"],62.4692)
        self.assertEqual(d["estimated_off_peak_rate"],47.9316)
        self.assertEqual(d["estimated_monthly_bill"],28605.56)

    def test_exemption_and_expiry(self):
        s = dict(profile="a1_tou",billing_enabled=True,sanctioned_kw=5,
                 off_peak_kwh=100,fca_per_kwh=2.41,ffca_exempt=True)
        d=estimate(s,46.85,34.53,False,date(2027,2,28))
        self.assertEqual(d["estimated_ffca_charge"],0)
        self.assertEqual(d["estimated_fca_charge"],0)
        d=estimate(s,46.85,34.53,False,date(2027,3,1))
        self.assertEqual(d["estimated_ffca_charge"],0)
        self.assertEqual(d["estimated_fca_charge"],241)

    def test_all_profiles(self):
        for key, (_,high,low) in PROFILES.items():
            with self.subTest(key=key):
                d=estimate(dict(profile=key,billing_enabled=True),high,low,False,date(2027,1,1))
                self.assertEqual(d["ffca_rate"],2.86)

    def test_local_midnight_and_base_unchanged(self):
        s=dict(profile="a1_tou",billing_enabled=True)
        d=snapshot(datetime(2026,12,1,0,tzinfo=PKT),s)
        self.assertEqual(d["ffca_rate"],2.86)
        self.assertEqual(d["current_rate"],34.53)
        self.assertEqual(snapshot(datetime(2027,3,1,0,tzinfo=PKT),s)["ffca_rate"],0)
