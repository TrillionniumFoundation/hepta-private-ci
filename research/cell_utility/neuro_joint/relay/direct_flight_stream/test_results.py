import unittest

from ..direct_flight.simulator import digest
from .run import lock
from .report import read
from .state import DAYS


class TestForwardResults(unittest.TestCase):
    def test_trace(self):
        stored = read("trajectory")
        self.assertEqual(stored["source"], lock())
        self.assertEqual(stored["source"], read("source"))
        trace = stored["online"]
        self.assertEqual(list(trace["days"]), list(DAYS))
        ledger = trace["wire"]
        self.assertEqual(ledger["total"], 12*7*48*220 + ledger["up"])
        self.assertEqual(ledger["total"], sum(ledger[k] for k in ("headers", "receipts", "up", "down")))
        self.assertEqual(ledger["messages"], 8064)
        self.assertEqual(trace["setup"]["wire"]["total"], 1876)
        old = trace["setup"]["supported"]
        for day in DAYS:
            v = trace["days"][day]
            self.assertEqual(old, v["start"])
            self.assertEqual(v["start"]+v["add"]-v["remove"], v["finish"])
            old = v["finish"]

    def test_comparison(self):
        frozen = read("trajectory")
        output = read("results")
        self.assertEqual(output["trajectory"], digest(frozen))
        self.assertEqual(output["source"], lock())
        costs = output["results"]["total"]
        comp = output["comparison"]
        self.assertEqual(costs["online"]["all_calls"], 4860)
        self.assertEqual(costs["same"]["all_calls"], 7632)
        self.assertEqual(costs["lag"]["setup_calls"], 3024)
        self.assertEqual(costs["online"]["scans"], frozen["online"]["counts"]["scans"])
        for k, row in costs.items():
            self.assertEqual(row["calls"]+row["setup_calls"], row["all_calls"])
            self.assertEqual(row["net_tenths"], 10*row["cheap"]-row["all_calls"])
            self.assertLessEqual(row["cheap"], row["feasible"])
            self.assertLessEqual(row["feasible"], costs["union"]["cheap"])
            self.assertAlmostEqual(comp["worst"][k]["net"]["average"]*640, row["net_tenths"])
            if k != "online":
                a = comp["versus"][k]["net"]
                self.assertEqual(a["better"]+a["worse"]+a["equal"], 64)
                self.assertAlmostEqual(a["average"]*640, costs["online"]["net_tenths"]-row["net_tenths"])

    def test_time(self):
        for phase in ("online", "paired"):
            clocks = [read(phase+"_time"+s) for s in ("", "_repeat")]
            self.assertEqual([r["reverse"] for r in clocks], [0, 1])
            for row in clocks:
                self.assertGreater(row["total"][0], row["online"]["through_trace"][0])
                if phase == "paired":
                    self.assertGreater(row["paired"]["total"][1], 0)
