import unittest

from ..direct_flight.simulator import digest
from ..direct_flight_period.policy import ORDER
from .run import lock
from .report import read
from .rule import NAMES, SHAMS, decide


class PublishedImplicit(unittest.TestCase):
    def test_causality(self):
        selected = read("selection")
        self.assertEqual(selected["source"], lock())
        self.assertEqual(len(selected["observed"]["panels"]), 17)
        from ..direct_flight_stream.state import DAYS
        for panel in selected["observed"]["panels"]:
            self.assertEqual(set(panel), set(NAMES))
            for name, item in panel.items():
                changes = item["changes"]
                self.assertEqual(len(changes), len(DAYS))
                path = [decide(name, day, changes[:i]) for i, day in enumerate(DAYS)]
                self.assertEqual(path, item["periods"])
                self.assertTrue(set(path) <= set(ORDER))

    def test_billing(self):
        selected = read("selection")
        for name in ("select_time", "select_time_repeat"):
            clocks = read(name)
            self.assertEqual(clocks["schedule"]["primary"]["choice"]["cpu"]["count"], 17*12)
        out = read("results")
        self.assertEqual(out["source"], lock())
        self.assertEqual(out["selection"], digest(selected))
        ex = out["experiment"]
        for row, panel in zip(ex["rows"], selected["observed"]["panels"], strict=True):
            for k, raw in row["policies"].items():
                w = dict(zip(ex["fields"], raw, strict=True))
                self.assertEqual(panel[k]["wire"], w["wire"])
                self.assertEqual(w["net"], w["cheap"]*10000-4860000-w["wire"])
                self.assertGreaterEqual(w["harm"], w["raw_harm"])
                self.assertGreaterEqual(row["oracle"], w["net"])
            self.assertEqual(len(row["daily"]), 12)
            for day in row["daily"]:
                self.assertEqual(len(day), 8)
                self.assertEqual(day[ex["order"].index(1)], [0]*5)
                for actions, flags, wins, _, bits in day:
                    self.assertGreaterEqual(actions, flags)
                    self.assertGreaterEqual(flags, abs(wins))
                    self.assertEqual(bits, 0)
            orders = row["orders"]
            self.assertGreaterEqual(orders["count"], 1)
            self.assertLessEqual(orders["minimum"]*orders["count"], orders["numerator"])
            self.assertGreaterEqual(orders["maximum"]*orders["count"], orders["numerator"])
            self.assertLessEqual(orders["maximum"], row["oracle"])
            self.assertLessEqual(orders["minimum"], row["policies"]["primary"][2])
        expected = sum((sum(row["policies"]["primary"][2]-row["policies"][name][2]
                            for name in SHAMS)) for row in ex["rows"][1:])/256
        self.assertAlmostEqual(expected, ex["margins"]["sham"]["mean"])
