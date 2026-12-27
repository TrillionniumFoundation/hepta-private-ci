"""Audit identities on aggregate files only."""
from pathlib import Path
import json
import unittest


class WholeResults(unittest.TestCase):
    def setUp(self):
        base = Path(__file__).parent
        self.record = json.loads((base/"results.json").read_bytes())
        self.u = self.record["utility"]
        self.s = self.u["all"]
        self.audit = self.record["usage"]["audit"]
        self.previous = json.loads((base.parent/"follow"/"results.json").read_bytes())["utility"]

    def test_common(self):
        for family in "RF":
            for time in "01":
                for block in ("all", "no_conflict"):
                    now = self.u[block][family+"2"+time]
                    last = self.previous[block][family+time]
                    for k in ("n", "full", "wrong", "empty", "orders", "products", "waits", "missed", "cents"):
                        self.assertEqual(now[k], last[k])

    def test_debit(self):
        for section, n in (("all", 102), ("no_conflict", 101)):
            for v in self.u[section].values():
                self.assertEqual(v["n"], n)
                self.assertEqual(v["full"]+v["wrong"]+v["empty"], n)
                self.assertEqual(v["positive"], n-41)
                self.assertEqual(v["unqueried"]+v["queries"], n)
                self.assertEqual(v["immediate"]+v["no_candidate"]+v["waits"], v["queries"])
                self.assertEqual(v["arrived"]+v["missed"], v["waits"])
                self.assertEqual(v["arrival_rate"], v["arrived"]/v["waits"] if v["waits"] else None)
                self.assertLessEqual(v["arrived_full"], v["arrived_target"])
                self.assertLessEqual(v["arrived_full"]+v["arrived_wrong"], v["arrived"])
                fee = v["orders"]+v["products"]+v["waits"]+2*v["missed"]
                self.assertEqual(v["cents"], 100*(v["full"]-v["wrong"])-fee)
                self.assertEqual(v["perfect_cents"], 100*v["reachable"]-fee)
                self.assertLessEqual(v["full"], v["reachable"])
                self.assertAlmostEqual(v["score"], v["cents"]/(n*100))

    def test_interactions(self):
        self.assertEqual(len(self.s), 26)
        self.assertEqual(self.record["approvals"], {"active_end": 0, "denied_after_wait": 1})
        self.assertEqual(self.audit["folds"], 49)
        self.assertEqual(self.audit["tasks"], 102)
        self.assertEqual(self.audit["comparisons"], 26*102)
        for metric in ("orders", "products", "waits"):
            self.assertEqual(self.audit[metric], sum(r[metric] for r in self.s.values()))
        for arm, selected in self.u["chosen"].items():
            self.assertEqual(sum(selected.values()), 102)
            self.assertEqual(selected.get("N", 0), self.s[arm]["unqueried"])
        traffic = self.record["usage"]["communication"]
        self.assertEqual(traffic["screen"]["count"], 26*102+1)
        self.assertEqual(traffic["view"]["count"], self.audit["frames"]+2)

    def test_oracles(self):
        ceiling = self.u["posthoc_cents"]
        self.assertEqual(ceiling["fixed"], max(self.s[k]["cents"] for k in self.s if k == "N" or len(k) == 3))
        self.assertLessEqual(ceiling["fixed"], ceiling["cell"])
        self.assertLessEqual(ceiling["cell"], ceiling["cell_and_fold"])
        self.assertLessEqual(ceiling["cell_and_fold"], ceiling["individual"])
        self.assertLessEqual(max(v["cents"] for v in self.s.values()), ceiling["cell_and_fold"])
        for key, pair in self.u["J_versus"].items():
            self.assertAlmostEqual(self.s["J"]["score"]-self.s[key]["score"], pair["per_task"])
