"""Billing calculations with explicit illustrative inputs."""
import sys
import types
import unittest
from pathlib import Path
from datetime import datetime

pkg = sys.modules.setdefault("lesco_tariff", types.ModuleType("lesco_tariff"))
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "lesco_tariff")]
from lesco_tariff.billing import estimate as estimate_for_date
from datetime import date

def estimate(*args):
    return estimate_for_date(*args, billing_date=date(2026, 11, 1))
from lesco_tariff.tariff import snapshot, PKT

class BillingTests(unittest.TestCase):
    def settings(self, **kw):
        return dict(profile="a1_tou", billing_enabled=True, sanctioned_kw=5,
                    mdi_kw=4, peak_kwh=100, off_peak_kwh=400, **kw)

    def test_prices(self):
        d = estimate(self.settings(), 46.85, 34.53, True)
        self.assertEqual(d["estimated_current_rate"], 59.0944)
        self.assertEqual(d["estimated_off_peak_rate"], 44.5568)

    def test_bill(self):
        d = estimate(self.settings(), 46.85, 34.53, False)
        self.assertEqual(d["estimated_energy_charge"], 18497)
        self.assertEqual(d["estimated_fc_charge"], 1615)
        self.assertEqual(d["estimated_fixed_charge"], 2700)
        self.assertEqual(d["estimated_gst"], 4106.16)
        self.assertEqual(d["estimated_monthly_bill"], 26918.16)
        self.assertEqual(d["estimated_average_rate"], 53.8363)

    def test_tax(self):
        d = estimate(self.settings(non_atl=True), 46.85, 34.53, True)
        self.assertEqual(d["estimated_income_tax"], 2018.86)
        self.assertEqual(d["estimated_monthly_bill"], 28937.02)

    def test_fca_prior_and_qta(self):
        d = estimate(self.settings(fca_per_kwh=2, fca_kwh=300, qta_per_kwh=-1), 46.85, 34.53, True)
        self.assertEqual(d["estimated_fca_charge"], 600)
        self.assertEqual(d["estimated_qta_charge"], -500)
        self.assertEqual(d["estimated_monthly_bill"], 27036.16)

    def test_mdi_floor(self):
        s = self.settings()
        s["mdi_kw"] = 1
        self.assertEqual(estimate(s, 46.85,34.53,False)["estimated_fixed_charge"],1687.5)

    def test_unknown_load(self):
        s = self.settings()
        s["sanctioned_kw"] = 0
        self.assertIsNone(estimate(s,46.85,34.53,False)["estimated_monthly_bill"])

    def test_disabled_and_other_profiles(self):
        self.assertIsNone(estimate({"profile":"a1_tou"},46.85,34.53,False)["estimated_current_rate"])
        self.assertIsNotNone(estimate({"profile":"a2_tou","billing_enabled":True},46.85,34.53,False)["estimated_current_rate"])

    def test_base_sensor_unchanged(self):
        d = snapshot(datetime(2026,12,5,18,tzinfo=PKT),self.settings())
        self.assertEqual(d["current_rate"],46.85)
        self.assertEqual(d["estimated_current_rate"],62.4692)

    def test_zero_units(self):
        s = self.settings()
        s.update(peak_kwh=0,off_peak_kwh=0)
        d = estimate(s,46.85,34.53,False)
        self.assertEqual(d["estimated_monthly_bill"],3186)
        self.assertIsNone(d["estimated_average_rate"])
