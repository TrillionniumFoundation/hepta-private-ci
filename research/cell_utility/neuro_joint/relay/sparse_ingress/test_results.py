import json
from unittest import TestCase

from .lock import HERE,PREVIOUS
from .scoring import PASSES,PROFILES,gates


class Report(TestCase):
    def test_cost(self):
        result = json.loads((HERE/"results.json").read_text())
        old = json.loads((PREVIOUS/"results.json").read_text())
        self.assertEqual(result["gates"],gates(result["seeds"],old,result["audit"]))
        for group in result["seeds"].values():
            for b,rows in group.items():
                n = PROFILES[int(b)]
                audit = result["audit"][b]
                self.assertEqual(audit["ingress"],48*n+4*audit["support_sum"])
                self.assertEqual(audit["checked"],640*n)
                for method in ("central","full","split"):
                    a,z = rows[method+"_raw"],rows[method+"_sparse"]
                    self.assertEqual(a["ingress"],1280*n)
                    self.assertEqual(z["ingress"],audit["ingress"])
                    self.assertEqual(a["total"]-z["total"],1280*n-z["ingress"])
                    self.assertEqual(a["inner"],z["inner"])
                    self.assertEqual(a["abstain"],z["abstain"])
                    self.assertEqual(a["metadata"],z["metadata"])
                    self.assertEqual(z["total"],z["ingress"]+z["metadata"]+z["inner"]+z["counters"])
                    self.assertLess(z["total"],a["total"])

    def test_time(self):
        timing = json.loads((HERE/"timing.json").read_text())
        for b,group in timing["summary"].items():
            self.assertEqual(len(group),6)
            for name,stats in group.items():
                batches = (PROFILES[int(b)]+int(b)-1)//int(b)
                self.assertEqual(stats["samples"],len(timing["seeds"])*PASSES*batches)
                self.assertEqual(stats["total_ns"],sum(t[b]["timed"][name]["total_ns"]
                                                       for t in timing["seeds"].values()))
                self.assertTrue(0<stats["p50_ms"]<=stats["p95_ms"]<=stats["p99_ms"]<=stats["max_ms"])
