import unittest
from .report import read
from .run import lock, digest, RUNS
from .code import PROFILES
from .verify import reference
from ..direct_flight_rank.workers import generate


class PublishedMux(unittest.TestCase):
    def test_synthetic(self):
        result = read("results")
        previous = read("../direct_flight_fused/results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["prior"], digest(previous))
        self.assertEqual(result["ledger"]["rank"], previous["ledger"]["combined_rank"])
        for k, fields in reference(*generate()).items():
            row = result["ledger"][k]
            self.assertEqual(row["links"], [[u-1152, d-1150] for u, d in fields])
            self.assertEqual(row["tables"], result["ledger"]["rank"]["tables"])
            self.assertEqual([row["up"], row["down"]], list(map(sum, zip(*row["links"], strict=True))))
            self.assertEqual(row["total"], row["up"]+row["down"]+3080)
            self.assertEqual(row["confirmed"], 8092)
        for n in (144, 576):
            for k in PROFILES:
                item = result["checks"][str(n)][k]
                stale = item["stale"]
                self.assertEqual(stale["counted"]-stale["installed"], int(k != "full"))
                self.assertEqual(stale["aliases"], n//stale["period"]-1)
                self.assertEqual(sum(item["headers"]), stale["period"]*256)
                self.assertEqual(stale["rejected"], int(k == "full"))

    def test_clocks(self):
        labels = {k+"_"+op for k, op in RUNS}
        for i, name in enumerate(("time", "time_repeat")):
            times = read(name)
            self.assertEqual(times["reverse"], i)
            self.assertEqual(set(times["runs"]), labels)
            for run in times["runs"].values():
                self.assertEqual(len(run["rounds"]), 8)
                self.assertEqual(run["cpu_data"], sum(v[1] for v in run["endpoint_data"]))
                launch = run["launch"]
                totals = [launch[k][0] for k in ("socketpairs", "forked", "closed", "through_reporting")]
                self.assertEqual(totals, sorted(totals))
                for row in run["rounds"]:
                    self.assertEqual(row, sorted(row))
