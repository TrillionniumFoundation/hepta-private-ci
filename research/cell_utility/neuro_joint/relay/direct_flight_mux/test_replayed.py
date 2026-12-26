import unittest
from .report import read
from .replay import MODES, lock, digest


class PublishedReplay(unittest.TestCase):
    def test_prior(self):
        p = read("../direct_flight_delta/results")
        x = read("replayed")
        self.assertEqual(x["source"], lock())
        self.assertEqual(x["prior"], digest(p))
        for name in ("original", "exchanged"):
            self.assertEqual(x[name]["physical"], p[name]["physical"])
            new, old = x[name]["report"], p[name]["report"]
            trials = [new["original"]]+new["reordered"]
            anchors = [old["old_order"]]+old["new_orders"]
            self.assertEqual(len(trials), 17)
            for group, base in zip(trials, anchors, strict=True):
                self.assertEqual(len(group), 4)
                for row, prior in zip(group, base, strict=True):
                    self.assertEqual(set(row), set(MODES))
                    self.assertEqual(row["rank"][-1]-row["full"][-1], 2016)
                    self.assertLessEqual(row["rank"][-1]+4018, prior[9])
                    self.assertEqual([row[k][-1] for k in MODES], sorted(
                        [v[-1] for v in row.values()], reverse=True))
                    for up, down, tiny_u, tiny_d, amount in row.values():
                        self.assertEqual(up+down+3080, amount)
                        self.assertGreaterEqual(up, 1008)
                        self.assertGreaterEqual(down, 1008+14)
                        self.assertLessEqual(max(tiny_u, tiny_d), 1008)
