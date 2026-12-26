import unittest
from .bucket import certificate, ORDERED, CODES
from .report import read
from .run import lock, RUNS, digest


class PublishedBucket(unittest.TestCase):
    def test_replay(self):
        x = read("results")
        old = read("../direct_flight_mux/replayed")
        self.assertEqual(x["source"], lock())
        self.assertEqual(x["prior"], digest(old))
        self.assertEqual(x["certificate"], certificate())
        for name in ("original", "exchanged"):
            data, prior = x[name], old[name]
            physical = data["physical"]
            self.assertEqual(physical["total_calls"], 252+prior["physical"]["calls"])
            self.assertEqual(physical["total_scans"], physical["warm_scans"]+prior["physical"]["scans"])
            self.assertEqual(set(data["ledger"]), set(ORDERED))
            for kind, actual in data["ledger"].items():
                expected = data["report"]["original"][0][kind]
                self.assertEqual([actual["up"], actual["down"], actual["total"]],
                                 expected[:2]+[expected[-1]])
                self.assertEqual([actual["up"], actual["down"]], list(map(sum, zip(*actual["links"], strict=True))))
                self.assertEqual(actual["tables"], data["ledger"]["full"]["tables"])
                self.assertEqual(actual["confirmed"], 2044)
            a, b = data["report"], prior["report"]
            self.assertEqual(len(a["reordered"]), 16)
            for group, previous in zip([a["original"]]+a["reordered"],
                                       [b["original"]]+b["reordered"], strict=True):
                self.assertEqual(len(group), 4)
                for row, orig in zip(group, previous, strict=True):
                    self.assertEqual(set(row), set(CODES))
                    for kind in ("full", "day", "implicit"):
                        self.assertEqual(row[kind], orig[kind])
                    for u, d, _, _, total in row.values():
                        self.assertEqual(u+d+3080, total)
                    for lane in (0, 1):
                        self.assertEqual(row["bucket"][lane], row["full"][lane]-row["implicit"][lane+2])
                        self.assertLessEqual(row["bucket"][lane], row["header"][lane])

    def test_clocks(self):
        variants = {mode+"_"+op for mode, op in RUNS}
        for n, name in enumerate(("time", "time_repeat")):
            t = read(name)
            self.assertEqual(t["reverse"], n)
            for side in ("original", "exchanged"):
                self.assertEqual(set(t[side]["cycles"]), set(CODES))
                self.assertEqual(set(t[side]["process"]), variants)
                for row in t[side]["process"].values():
                    self.assertEqual(len(row["endpoint_data"]), 8)
                    self.assertEqual(row["cpu_data"], sum(v[1] for v in row["endpoint_data"]))
                    self.assertLessEqual(row["cpu_codec"], row["cpu_data"])
                    for q in row["rounds"]:
                        self.assertEqual(sorted(q), q)
