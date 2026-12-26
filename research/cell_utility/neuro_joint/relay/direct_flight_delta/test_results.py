import unittest

from ..direct_flight.simulator import digest
from .report import read
from .replay import bill
from .run import lock


class PublishedDelta(unittest.TestCase):
    def test_public_replay(self):
        results = read("results")
        selected = read("../direct_flight_factor/selection")
        self.assertEqual(results["source"], lock())
        self.assertEqual(results["selection"], digest(selected))
        for name in ("original", "exchanged"):
            report = results[name]["report"]
            panels = selected[name]["observed"]["panels"]
            self.assertEqual(report["barriers"], 17*4*144)
            for batches, prior in zip([report["old_order"]]+report["new_orders"], panels, strict=True):
                for row, actual in zip(batches, prior, strict=True):
                    self.assertEqual(row, bill(row[:6]))
                    self.assertEqual(row[6], actual["11"][5])
                    self.assertGreaterEqual(row[-1], 0)
                    self.assertGreaterEqual(min(row[:6]), 7*144*5)
            rows = [x for panel in report["new_orders"] for x in panel]
            self.assertEqual(report["totals"], list(map(sum, zip(*rows, strict=True))))
            self.assertEqual(report["wins"], sum(x[-1] > 0 for x in rows))
            self.assertEqual(report["worst"], min(x[-1] for x in rows))
