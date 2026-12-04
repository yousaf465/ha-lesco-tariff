"""Pure Python tests; no Home Assistant install needed."""
import sys
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

package = types.ModuleType('lesco_tariff')
package.__path__ = [str(Path(__file__).resolve().parents[1] / 'custom_components' / 'lesco_tariff')]
sys.modules['lesco_tariff'] = package
from lesco_tariff.tariff import PKT, snapshot, peak_start_hour


class TariffTests(unittest.TestCase):
    def test_every_month_and_boundaries(self):
        for month, hour in enumerate([17,17,18,18,18,19,19,19,18,18,18,17], 1):
            self.assertEqual(peak_start_hour(month), hour)
            for h, m, peak in [(hour-1,59,False),(hour,0,True),(hour+3,59,True),(hour+4,0,False)]:
                s = snapshot(datetime(2026, month, 15, h, m, tzinfo=PKT), {'profile':'a1_tou'})
                self.assertEqual(s['peak'], peak)
                self.assertEqual(s['current_rate'], 46.85 if peak else 34.53)

    def test_month_transition(self):
        s = snapshot(datetime(2026, 5, 31, 23, tzinfo=PKT), {'profile':'a1_tou'})
        self.assertEqual(s['next_change'], datetime(2026,6,1,19,tzinfo=PKT))

    def test_utc(self):
        s = snapshot(datetime(2026,12,1,12,tzinfo=timezone.utc), {'profile':'a1_tou'})
        self.assertTrue(s['peak'])

    def test_flat(self):
        s = snapshot(datetime(2026,12,1,18,tzinfo=PKT), {'profile':'a1_unprotected_300'})
        self.assertEqual(s['current_rate'], 33.10)
        self.assertEqual(s['active_tariff'], 'flat')
        self.assertIsNone(s['peak_rate'])

    def test_override(self):
        s = snapshot(datetime(2026,12,1,18,tzinfo=PKT), {'profile':'a1_tou','override_rates':True,'peak_rate':50,'off_peak_rate':30,'adjustment':2})
        self.assertEqual(s['current_rate'],52)

    def test_review(self):
        self.assertTrue(snapshot(datetime(2027,1,1,tzinfo=PKT), {'profile':'a1_tou'})['review_due'])

    def test_custom_flat(self):
        s = snapshot(datetime(2026,12,1,10,tzinfo=PKT), {'profile':'custom_flat','peak_rate':25,'off_peak_rate':10})
        self.assertEqual(s['current_rate'],25)

if __name__ == '__main__':
    unittest.main()
