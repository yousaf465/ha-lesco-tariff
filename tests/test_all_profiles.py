"""Every configured category is covered and has a price estimate."""
import sys, types, unittest
from pathlib import Path
pkg = sys.modules.setdefault("lesco_tariff", types.ModuleType("lesco_tariff"))
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "lesco_tariff")]
from lesco_tariff.const import PROFILES
from lesco_tariff.billing import FIXED, estimate as estimate_for_date, income_tax
from datetime import date

def estimate(*args):
    return estimate_for_date(*args, billing_date=date(2026, 11, 1))

class AllProfiles(unittest.TestCase):
    def test_all(self):
        self.assertEqual(set(PROFILES),set(FIXED))
        for profile, (_,high,low) in PROFILES.items():
            with self.subTest(profile=profile):
                d=estimate(dict(profile=profile,billing_enabled=True,sanctioned_kw=20,mdi_kw=8),high,low,False)
                self.assertIsNotNone(d["estimated_current_rate"])
                self.assertIsNotNone(d["estimated_monthly_bill"])
    def test_commercial(self):
        d=estimate(dict(profile="a2_small",billing_enabled=True,off_peak_kwh=100),37.44,None,False)
        self.assertEqual(d["estimated_fixed_charge"],1000)
        self.assertGreater(d["estimated_income_tax"],0)
    def test_demand(self):
        d=estimate(dict(profile="b2_tou",billing_enabled=True,sanctioned_kw=100,mdi_kw=10),35.68,22.83,False)
        self.assertEqual(d["billable_kw"],25)
        self.assertEqual(d["estimated_fixed_charge"],31250)
    def test_protected(self):
        d=estimate(dict(profile="a1_protected_200",billing_enabled=True,sanctioned_kw=2,off_peak_kwh=150),13.01,None,False)
        self.assertEqual(d["estimated_energy_charge"],1704.5)
    def test_wrong_slab(self):
        d=estimate(dict(profile="a1_protected_200",billing_enabled=True,sanctioned_kw=2,off_peak_kwh=250),13.01,None,False)
        self.assertIsNone(d["estimated_monthly_bill"])
    def test_income_tax(self):
        self.assertEqual(income_tax(500,"commercial",False),0)
        self.assertEqual(income_tax(10000,"industrial",False),1000)
        self.assertEqual(income_tax(30000,"commercial",False),3150)
        self.assertEqual(income_tax(30000,"industrial",False),2450)
        self.assertEqual(income_tax(25000,"domestic",True),1875)
    def test_minimum(self):
        d=estimate(dict(profile="d1_flat",billing_enabled=True),39.87,None,False)
        self.assertEqual(d["estimated_minimum_topup"],2000)
    def test_seasonal(self):
        self.assertAlmostEqual(PROFILES["f_b1_flat"][1],26.23*1.25)
    def test_additional_tax(self):
        d=estimate(dict(profile="a2_small",billing_enabled=True,off_peak_kwh=100,further_tax_pct=4,extra_tax_pct=5,retailer_tax_pct=5),37.44,None,False)
        self.assertGreater(d["estimated_further_tax"],0)
        self.assertGreater(d["estimated_extra_tax"],0)
        self.assertGreater(d["estimated_retailer_tax"],0)
