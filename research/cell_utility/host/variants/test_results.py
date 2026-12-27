"""Aggregate invariants and evidence reconciliation without access to any simulation archive."""
import json
from pathlib import Path
import unittest


class Reconcile(unittest.TestCase):
    def test_approval_and_replay(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(r["registration"], dict(dropped_source=1, denied_stale=2,
                                                restored_outcomes=306, active_end=0))
        self.assertEqual(r["initial"]["training"]["G"], r["rebuilt"]["training"]["G"])
        self.assertEqual(set(r["rebuilt"]["training"]), {"G"})
        for stage, size in (("initial", 24), ("rebuilt", 3)):
            phase = r[stage]
            self.assertEqual(phase["folds"], phase["audit"]["folds"])
            self.assertEqual(phase["audit"]["comparisons"], size*102)
            self.assertEqual(phase["traffic"]["fit"]["count"], phase["folds"])
            self.assertEqual(phase["traffic"]["quote"]["count"], size*102+1)
            self.assertEqual(phase["traffic"]["final"]["count"], size*102+1)
            self.assertEqual(phase["audit"]["replacement"], 61)
            self.assertEqual(phase["audit"]["status_conflicts"], 1)
            self.assertLessEqual(phase["audit"]["feasible1"], phase["audit"]["feasible2"])
            self.assertLessEqual(phase["audit"]["feasible2"], phase["audit"]["feasible0"])
            self.assertLessEqual(phase["audit"]["feasible0"], 60)

    def test_all_costs(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        policy = r["utility"]["by_policy"]
        self.assertEqual(len(policy), 24)
        for name, row in policy.items():
            actual = r["initial"]["overhead"][name]
            self.assertEqual(row["inventory_reads"], actual.get("products", 0))
            self.assertEqual(row["order_reads"], actual.get("orders", 0))
            self.assertEqual(row["full"]+row["wrong"]+row["refused"], 102)
            self.assertEqual(row["nonconflict"]["n"], 101)
            self.assertEqual(row["full"], row["nonconflict"]["full"])
            self.assertLessEqual(row["full"], r["initial"]["audit"]["feasible"+name[-1]])
            if name[-1] != "0":
                self.assertLessEqual(row["inventory_reads"], 102*int(name[-1]))
            passed = row["full"]-row["wrong"]
            self.assertAlmostEqual(row["score"]*102, passed-.01*(row["order_reads"]+row["inventory_reads"]))
            self.assertAlmostEqual(row["marginal"]*102, passed-.01*row["inventory_reads"])
        for name, d in r["utility"]["mixed_versus"].items():
            self.assertAlmostEqual(d["task_delta"]*102, d["value_delta"]-.01*d["read_delta"])
            self.assertAlmostEqual(d["account_delta"], policy["M2"]["account"]-policy[name]["account"])
