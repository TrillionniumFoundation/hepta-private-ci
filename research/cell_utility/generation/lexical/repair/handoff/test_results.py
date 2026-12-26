"""Cross-check cost sharing, coverage and the independent archived panels."""
import json
from math import comb,ceil
from pathlib import Path
import unittest


class Cost(unittest.TestCase):
    def test_reports(self):
        here = Path(__file__).resolve().parent
        lock = json.loads((here/"lock.json").read_text())
        result = json.loads((here/"results.json").read_text())
        self.assertEqual(lock["total_five"],comb(82,5))
        self.assertGreater(lock["count_five"],0)
        self.assertTrue(all(v==lock["normal"] for v in lock["cache"]))
        self.assertEqual(lock["normal"]["requests"],82*6+241)
        for name,row in lock["runs"].items():
            self.assertEqual(row["before_per_endpoint"],0)
            self.assertEqual(row["after_first_per_endpoint"],1)
            self.assertEqual(row["teacher"]["mean"]+row["student"]["mean"],82)
            self.assertEqual(row["student"]["mean"],row["independent"]["mean"])
            self.assertEqual(row["teacher_requests"]+row["student_requests"],733)
            self.assertAlmostEqual(row["teacher_cost_per_case"]-row["after_escalation_per_case"],5)
            self.assertLessEqual(row["teacher"]["high"],9 if name=="serial" else 18)
            if name!="serial":
                self.assertEqual(row["bytes_per_two_way_run"],84*ceil(41/int(name)))
        self.assertEqual(result["overlap"]["large_training_overlap"],0)
        for name,panel in result["panels"].items():
            n = panel["n"]
            self.assertEqual(n,160 if name=="large" else 82)
            self.assertEqual(panel["audit"]["changed_states"],0)
            for model,row in panel["models"].items():
                self.assertEqual(row["reads"],6*n)
                self.assertEqual(row["accepted"]["mean"]+row["rejected"]["mean"],n)
                self.assertEqual(row["reads"]+row["accepted"]["mean"]+row["writes"]["mean"],
                                 row["calls"]["mean"])
                if model in lock["runs"]:
                    self.assertEqual(row["passed"]["low"],n)
                    self.assertEqual(row["perfect"],32)
        self.assertTrue(result["no_extra_interventions"])
