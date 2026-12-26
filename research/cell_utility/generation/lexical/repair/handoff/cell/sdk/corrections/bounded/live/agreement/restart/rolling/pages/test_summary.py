import unittest

from ..engine import CUTS
from .layout import MODES, PAGES
from .summary import read, summary, interval, charge


class Recount(unittest.TestCase):
    def test_equivalent_counts(self):
        p = 512
        extra_old, extra_new = 7, 2
        data = dict(transactions=1, db_wchar=4*p+540+(p+8)*extra_old+p*extra_new,
                    db_syscw=10+3*extra_old+extra_new)
        fitted = charge(data, p)
        self.assertEqual(fitted["fitted_old"], str(extra_old))
        self.assertEqual(fitted["fitted_new"], str(extra_new))

    def test_prices(self):
        lines = {1: (10, 3), 2: (11, 4), 3: (15, 1), 4: (20, 1)}
        self.assertEqual(interval(lines, 1), {"low": "0", "high": "5/2"})
        self.assertIsNone(interval(lines, 2))
        self.assertEqual(interval(lines, 3), {"low": "5/2", "high": None})
        self.assertIsNone(interval(lines, 4))

    def test_replay(self):
        values = summary()
        self.assertEqual(read("summary.json"), values)
        raw = read("results.json")
        for size in PAGES:
            for mode in MODES:
                group = values[mode]["data"][str(size)]
                self.assertEqual((group["events"], group["wrong"], group["trials"]), (5475, 809, 592))
                self.assertEqual(group["both"]["transactions"], 36588)
                self.assertEqual(group["restart_ns"]["count"], 12)
                synthetic = raw["synthetic"][str(size)][mode]
                self.assertEqual(set(synthetic["cuts"]), set(CUTS))
                self.assertTrue(all(synthetic["controls"]["refused"].values()))
                self.assertEqual(synthetic["stress"]["events"], 5008)
                self.assertGreater(synthetic["stress"]["overflow"]["reader"], 0)
                self.assertEqual(synthetic["stress"]["duplicate"], 1)
