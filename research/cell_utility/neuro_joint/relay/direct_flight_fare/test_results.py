import unittest
from ..direct_flight.simulator import digest
from .report import read
from .experiment import summarize
from .decision import FIELDS, RULES
from .run import lock


class PublishedFare(unittest.TestCase):
    def test_traces(self):
        selected = read("selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            meta = obs["meta"]
            self.assertEqual(meta["wire"], sum(map(sum, meta["links"])))
            self.assertEqual(meta["wire"], 19*sum(meta["counts"][1:])+7*1545)
            self.assertLessEqual(max(meta["local_coverage"]), meta["shared_coverage"])
            self.assertEqual(len(obs["panels"]), 17)
            for panel in obs["panels"]:
                self.assertEqual(panel["base_calls"], 4860+panel["fallback"]+panel["direct_price"])
                policies = panel["policies"]
                self.assertEqual(set(policies), set(RULES))
                self.assertEqual(policies["all"][0], panel["eligible"])
                self.assertEqual(policies["never"][:10], [0]*10)
                self.assertLessEqual(policies["local"][5], policies["pooled"][5])
                self.assertLessEqual(policies["local"][6], policies["pooled"][6])
                for key, row in policies.items():
                    v = dict(zip(FIELDS, row, strict=True))
                    self.assertLessEqual(v["new_delay"], v["all_delay"])
                    self.assertLessEqual(v["all_delay"], v["queries"])
                    self.assertEqual(v["wire"], meta["wire"] if key == "pooled" else 0)
                    self.assertEqual(v["margin"], v["gains"]*10000-v["queries"]*1000-v["wire"])
                    if key != "all":
                        self.assertLessEqual(v["queries"], 96)
                        self.assertEqual(v["repeat_cell_days"], 0)

    def test_paired(self):
        selected, scored = read("selection"), read("results")
        self.assertEqual(scored["source"], lock())
        self.assertEqual(scored["selection"], digest(selected))
        self.assertEqual(scored["base_score"], digest(read("../direct_flight_purchase/results")))
        for name in ("original", "exchanged"):
            obs = selected[name]["observed"]
            report = scored[name]["report"]
            self.assertEqual(report, summarize(obs, report["placements"]))
            for panel, record in zip(obs["panels"], report["placements"], strict=True):
                self.assertEqual(panel["policies"]["all"][1], record["available"])
                for key, row in panel["policies"].items():
                    self.assertEqual(row[1]+sum(record["missed"][key]), record["available"])
                    if key != "all":
                        self.assertLessEqual(row[1], record["cap_best"])
