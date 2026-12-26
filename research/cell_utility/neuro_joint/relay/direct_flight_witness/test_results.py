import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock
from .experiment import summarize, VIEWS


class PublishedWitness(unittest.TestCase):
    def test_selected(self):
        selected = read("selection")
        base = read("../direct_flight_visibility/selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            self.assertEqual(len(obs["panels"]), 17)
            for row, old in zip(obs["panels"], base[name]["observed"]["panels"], strict=True):
                self.assertEqual(row["views"]["local"], old["views"]["local"])
                self.assertEqual(row["views"]["full"], old["views"]["sync"])
                previous = (0, 0)
                for key in VIEWS:
                    n, c, s, r, b, v, _ = row["views"][key]
                    if key in ("gate", "complete"):
                        link = row["links"][("gate", "complete").index(key)]
                        self.assertEqual(sum(link), b)
                        self.assertGreaterEqual(min(link), 924)
                    self.assertGreaterEqual(n, previous[0])
                    self.assertGreaterEqual(c, previous[1])
                    self.assertLessEqual(c, min(n, 96))
                    self.assertGreaterEqual(s, c)
                    self.assertGreaterEqual(c, r)
                    gap, absent, added, capped, same = row["differences"][key]
                    self.assertEqual(n-c, capped)
                    self.assertEqual(n+gap, row["views"]["full"][0])
                    self.assertEqual(c+absent-added, row["views"]["full"][1])
                    self.assertEqual(same, not (gap or absent or added))
                    self.assertEqual(v, c*9000-b)
                    previous = n, c

    def test_paired(self):
        selected, scored = read("selection"), read("results")
        base = read("../direct_flight_visibility/results")
        self.assertEqual(scored["selection"], digest(selected))
        self.assertEqual(scored["source"], lock())
        self.assertEqual(scored["base_score"], digest(base))
        for name in ("original", "exchanged"):
            obs, report = selected[name]["observed"], scored[name]["report"]
            self.assertEqual(report, summarize(obs))
            self.assertEqual(report["views"]["full"]["totals"], base[name]["report"]["views"]["sync"]["totals"])
