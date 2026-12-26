import unittest

from ..direct_flight_period.policy import NAMES, ORDER
from .report import read
from .run import lock


class PublishedOracle(unittest.TestCase):
    def test_costs(self):
        out = read("results")
        self.assertEqual(out["source"], lock())
        ex = out["experiment"]
        self.assertEqual(ex["rates"], [0, 1, 10])
        self.assertEqual(len(ex["rows"]), 17)
        for row in ex["rows"]:
            graph = row["graph"]
            self.assertEqual(graph["retained_paths"]+graph["omitted_paths"], 8**12)
            self.assertLessEqual(graph["transitions_total"], 4096)
            self.assertLessEqual(max(graph["nodes"]), 64)
            self.assertEqual(row["replay"]["checked"]+len(row["replay"]["pruned"]), len(NAMES))
            for rate, item in zip(ex["rates"], row["rates"], strict=True):
                self.assertEqual(len(item["path"]), 12)
                self.assertTrue(set(item["path"]) <= set(ORDER))
                self.assertEqual(item["net"], 10000*item["cheap"]-4860000-rate*item["wire"])
                self.assertLessEqual(item["cheap"], sum(ex["supply"]))
                self.assertGreaterEqual(item["upper"], item["fixed_net"])
                self.assertGreaterEqual(item["upper"], item["net"])
                self.assertGreaterEqual(item["harm"], item["harm_min_bound"])
                self.assertLessEqual(item["harm"], item["harm_max_bound"])
                self.assertGreaterEqual(item["harm"], item["raw_harm"])
                self.assertEqual(item["gap"], item["net"]-item["fixed_net"])
                self.assertEqual(item["gap_less_signal"], item["gap"]-item["actual_signal_fee"])
                budget = item["strict_call_budget"]
                remaining = item["gap"]-rate*504
                if budget >= 0:
                    self.assertLess(budget*1000, remaining)
                self.assertGreaterEqual((budget+1)*1000, remaining)
                if graph["exact"]:
                    self.assertEqual(item["upper"], item["net"])
                    self.assertGreaterEqual(item["gap"], 0)
                    self.assertGreaterEqual(item["gain_verified"], item["actual_signal_fee"])
                    self.assertEqual(row["replay"]["checked"], len(NAMES))
                    self.assertGreaterEqual(item["ties"], 1)
                    self.assertLessEqual(item["ties"], 8**12)
