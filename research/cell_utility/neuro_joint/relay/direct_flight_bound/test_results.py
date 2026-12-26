import unittest
from .run import lock
from .report import read


class CalendarBound(unittest.TestCase):
    def test_records(self):
        output = read("results")
        self.assertEqual(output["source"], lock())
        for split in ("original", "exchanged"):
            result = output[split]["comparison"]
            self.assertEqual(len(result["panels"]), 17)
            for j, panel in enumerate(result["panels"], start=-1):
                self.assertEqual(panel["order"], j)
                self.assertEqual(panel["checks"], 4 if split == "original" else 17 if j == -1 else 0)
                totals = panel["totals"]
                self.assertEqual(len(panel["days"]), 12)
                self.assertEqual(dict(zip(result["fields"], map(sum, zip(*panel["days"])))), totals)
                misses = sum(totals[k] for k in ("stale_positive", "stale_negative", "transfer_cheaper"))
                self.assertEqual(misses+totals["upper"]+totals["unserviceable"], 4608)
                self.assertLessEqual(totals["empty_forced"], misses)
                self.assertLessEqual(totals["empty_forced"], totals["witness_gain_after_empty_retry"])
                self.assertEqual(panel["gap"], totals["upper"]-totals["witness"])
                self.assertGreaterEqual(panel["gap"], 0)
