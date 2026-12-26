import json
from unittest import TestCase

from .frames import COUNTERS,HEADER
from .lock import HERE,PREVIOUS
from .scoring import PASSES,PROFILES,gates


class Measured(TestCase):
    def test_bytes(self):
        outcome = json.loads((HERE/"results.json").read_text())
        old = json.loads((PREVIOUS/"results.json").read_text())
        self.assertEqual(outcome["gates"],gates(outcome["seeds"],old))
        for s,group in outcome["seeds"].items():
            self.assertEqual(outcome["setup"][s],dict(central=6576,distributed=7011))
            for b,rows in group.items():
                n = PROFILES[int(b)]
                for name,row in rows.items():
                    self.assertEqual(row["steps"],n)
                    self.assertEqual(row["ingress"],1280*n)
                    self.assertEqual(row["status"],(n+3)//4 if b!="1" else n)
                    self.assertEqual(row["batches"],(n+int(b)-1)//int(b))
                    self.assertEqual(row["counters"],COUNTERS.size*row["batches"])
                    self.assertEqual(row["inner"],row["status"]+row["requests"]+row["responses"])
                    self.assertEqual(row["total"],row["ingress"]+row["inner"]+row["metadata"]+
                                     row["counters"])
                    if name=="full":
                        self.assertEqual(row["metadata"],16*HEADER.size*row["batches"])
                        self.assertEqual(row["responses"],280*n)
                    if name=="central":
                        self.assertEqual(row["metadata"],2*HEADER.size*row["batches"])
                    if name=="signed":
                        self.assertLessEqual(row["inner"],n*(40 if b=="1" else 35))

    def test_clock(self):
        timing = json.loads((HERE/"timing.json").read_text())
        for b,group in timing["summary"].items():
            for name,stats in group.items():
                batches = (PROFILES[int(b)]+int(b)-1)//int(b)
                self.assertEqual(stats["samples"],len(timing["seeds"])*PASSES*batches)
                self.assertEqual(stats["total_ns"],sum(t[b]["timed"][name]["total_ns"]
                                                       for t in timing["seeds"].values()))
                self.assertTrue(0<stats["p50_ms"]<=stats["p95_ms"]<=stats["p99_ms"]<=stats["max_ms"])
