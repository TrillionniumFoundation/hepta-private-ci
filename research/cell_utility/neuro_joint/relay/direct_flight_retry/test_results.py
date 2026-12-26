import unittest
from ..direct_flight.simulator import digest
from .policy import FIELDS, POLICIES
from .report import read
from .run import lock
from .experiment import RESULT, prices


class PublishedRetry(unittest.TestCase):
    def test_selected(self):
        selected = read("selection")
        self.assertEqual(selected["source"], lock())
        for name in ("original", "exchanged"):
            for k, panels in selected[name]["observed"]["panels"].items():
                self.assertEqual(len(panels), 17)
                for panel in panels:
                    self.assertEqual(set(panel), set(POLICIES))
                    entries = {key: dict(zip(FIELDS, row, strict=True)) for key, row in panel.items()}
                    for key, q in entries.items():
                        self.assertEqual(q["extra"], q["direct_retry"]+q["transfer_retry"])
                        self.assertEqual(q["calls"], 4860+q["extra"])
                        self.assertEqual(q["wire"], 3080+q["up"]+q["down"]+70*(576//int(k)))
                        self.assertLessEqual(q["rounds"], q["extra"])
                        self.assertLessEqual(q["extra"], q["rounds"]*q["max_batch"])
                        self.assertLessEqual(q["max_batch"], 8)
                        self.assertEqual(q["feasible"], 4608-q["empty"]+q["rescued"])
                        if "all" in key:
                            self.assertEqual(q["extra"], q["empty"])
                        if "direct" in key:
                            self.assertEqual(q["transfer_retry"], 0)
                    keys = ("none", "direct_isolated", "conditional_isolated", "all_isolated")
                    counts = [entries[k]["extra"] for k in keys]
                    self.assertEqual(counts, sorted(counts))

    def test_scored(self):
        selected = read("selection")
        results = read("results")
        self.assertEqual(results["source"], lock())
        self.assertEqual(results["selection"], digest(selected))
        for name in ("original", "exchanged"):
            report = results[name]["report"]
            for k, panels in selected[name]["observed"]["panels"].items():
                self.assertEqual(report["budgets"][k], prices(panels, report["rows"][k]))
                for panel, scores in zip(panels, report["rows"][k], strict=True):
                    for policy, values in scores.items():
                        q = dict(zip(FIELDS, panel[policy], strict=True))
                        v = dict(zip(RESULT, values, strict=True))
                        self.assertEqual(v["net"], v["cheap"]*10000-q["calls"]*1000-q["wire"])
                        self.assertEqual(v["gain"], q["rescued"]+v["primary_delta"])
                        self.assertLessEqual(v["cheap"], q["feasible"])
                        self.assertEqual(v["margin"], v["net"]-scores["none"][1])
                        if "isolated" in policy:
                            self.assertEqual(v["primary_delta"], 0)
                            self.assertEqual(v["wire_delta"], 0)
                        if "all" in policy:
                            self.assertEqual(q["feasible"], report["available"])
