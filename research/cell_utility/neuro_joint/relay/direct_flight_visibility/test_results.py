import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .experiment import summarize, VIEWS


class PublishedViews(unittest.TestCase):
    def test_selected(self):
        selected = read("selection")
        base = read("../direct_flight_fare/selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            self.assertEqual(len(obs["panels"]), 17)
            for row, old in zip(obs["panels"], base[name]["observed"]["panels"], strict=True):
                self.assertEqual((row["calls"], row["scans"]), (old["base_calls"], old["base_scans"]))
                for k in ("up", "down"):
                    self.assertGreaterEqual(row[k], 1848)
                    self.assertEqual((row[k]-1848) % 19, 0)
                previous = [0, 0]
                for key in VIEWS:
                    n, c, s, r, b, v, _ = row["views"][key]
                    self.assertLessEqual(previous[0], n)
                    self.assertLessEqual(previous[1], c)
                    self.assertLessEqual(c, min(n, 96))
                    self.assertLessEqual(c, s)
                    self.assertLessEqual(r, c)
                    self.assertEqual(b, row["up"]+row["down"] if key == "sync" else 0)
                    self.assertEqual(v, c*9000-b)
                    previous = [n, c]

    def test_paired(self):
        selected, scored = read("selection"), read("results")
        base = read("../direct_flight_fare/results")
        self.assertEqual(scored["selection"], digest(selected))
        self.assertEqual(scored["source"], lock())
        self.assertEqual(scored["base_score"], digest(base))
        for name in ("original", "exchanged"):
            obs, report = selected[name]["observed"], scored[name]["report"]
            self.assertEqual(report, summarize(obs, report["placements"]))
            for j, (row, reasons) in enumerate(zip(obs["panels"], report["placements"], strict=True)):
                self.assertEqual(sum(reasons), base[name]["report"]["placements"][j]["available"])
                for i, key in enumerate(VIEWS):
                    self.assertEqual(sum(reasons[:i+1]), row["views"][key][0])
