import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .buy import RULES, PRICES, FIELDS


class PublishedPurchase(unittest.TestCase):
    def test_histories(self):
        out = read("selection")
        self.assertEqual(out["source"], lock())
        for role in ("original", "exchanged"):
            panels = out[role]["observed"]["panels"]
            self.assertEqual(len(panels), 17)
            for panel in panels:
                candidates = sum(panel["candidate_counts"])
                for price in PRICES:
                    for rule in RULES:
                        data = dict(zip(FIELDS, panel["prices"][str(price)][rule], strict=True))
                        c, h = data["queries"], data["gains"]
                        self.assertEqual(c, sum(data["cell_counts"]))
                        self.assertEqual(h, sum(data["cell_gains"]))
                        self.assertEqual(data["net_cents"], h*100-c*price)
                        self.assertLessEqual(data["extra_rounds"], data["rounds"])
                        self.assertLessEqual(data["rounds"], c)
                        if rule != "all":
                            self.assertEqual(data["repeat_cell_days"], 0)
                            self.assertLessEqual(max(data["cell_counts"]), 12)
                        else:
                            self.assertEqual(c, candidates)
                        if rule == "never" or rule == "cold" and price >= 10:
                            self.assertEqual(c, 0)

    def test_scoring(self):
        selected = read("selection")
        out = read("results")
        self.assertEqual(out["source"], lock())
        self.assertEqual(out["selection"], digest(selected))
        for role in ("original", "exchanged"):
            report = out[role]["report"]
            upper = sum(v["available"] for v in report["placements"][1:])
            for price in PRICES:
                for rule in RULES:
                    info = report["summary"][str(price)][rule]
                    n = info["totals"]
                    self.assertEqual(n["net_cents"], 100*n["gains"]-price*n["queries"])
                    self.assertLessEqual(info["interval"][0], upper)
                    self.assertGreaterEqual(info["interval"][1], upper)
                    if rule == "all":
                        self.assertEqual(info["interval"], [upper, upper])
