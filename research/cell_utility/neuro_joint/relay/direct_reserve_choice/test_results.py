import unittest
from fractions import Fraction as F
from .run import root,lock,DOMAINS
from .report import read,rows,charges


class Results(unittest.TestCase):
    def setUp(self):
        self.frozen,self.results = read("decisions.json"),read("results.json")

    def test_chronology(self):
        self.assertEqual(self.results["source"],lock())
        self.assertEqual(self.frozen["source"],lock())
        self.assertEqual(self.results["prior"],root(self.frozen))
        rule = self.frozen["stability"]
        self.assertEqual(sum(rule["bootstrap"]),20000)
        self.assertEqual(sum(sum(v) for v in rule["leave_one"].values()),109)
        self.assertEqual(sum(g[d]["rows"] for half in rule["halves"] for g in [half["other_half"]] for d in DOMAINS),436)

    def test_bounds(self):
        for d in DOMAINS:
            panel = rows(self.results,d)
            ledger = charges(self.frozen,d)
            for name,f in panel.items():
                c = ledger[name]
                self.assertEqual(f["agent_cost_unavailable"]+f["user_cost_unavailable"],0)
                self.assertEqual(2*f["calls"],c["request"])
                if "/" not in name:
                    self.assertEqual(c["reported"]+c["late"]+c["lost_reports"],0)
                    continue
                mode,lag,cap,refund = name.split("/")
                self.assertEqual(c["reported"]+c["late"]+2*c["lost_reports"],c["request"])
                self.assertEqual(c["spent10"],12*c["accepted"]-10*c["credits"])
                self.assertLessEqual(c["spent10"],c["peak10"])
                if cap!="None":
                    self.assertLessEqual(c["peak10"],int(cap))
                if refund=="no_credit" or lag=="None":
                    self.assertEqual(c["credits"],0)
                self.assertGreaterEqual(F(f["net_minus_fallback"]),-F(c["spent10"],10))
                if cap=="0":
                    self.assertEqual(F(f["net_minus_fallback"]),0)

    def test_timing(self):
        for mode in ("global","keyed"):
            a,b = [read(k)[mode] for k in ("clock.json","clock_repeat.json")]
            self.assertEqual(a["inputs"],b["inputs"])
            for clock in (a,b):
                self.assertEqual(clock["calls"],220)
                self.assertEqual(clock["updates"],73)
                self.assertLess(clock["max_abs"],1e-12)
                self.assertGreater(min(x["cpu_ns"] for x in clock["timing"].values()),0)


if __name__=="__main__":
    unittest.main()
