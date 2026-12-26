"""Offline consistency checks for both finite panels."""
import json
from pathlib import Path
import unittest


class Reports(unittest.TestCase):
    def test_counts(self):
        here = Path(__file__).resolve().parent
        for name,n in (("lock",82),("results",161)):
            data = json.loads((here/(name+".json")).read_text())
            data = data.get("training",data)
            self.assertEqual(data["distinct_answers"],n)
            ref = data["strict_reference"]
            self.assertEqual(ref["total"],n)
            self.assertEqual(ref["reads"],5*n)
            self.assertEqual(ref["checks"],n)
            self.assertEqual(len(data["normal"]),10)
            for k,row in data["normal"].items():
                self.assertEqual(row["total"],n)
                self.assertEqual(row["checks"],n)
                self.assertEqual(row["extra"],sum(row["extra_by_group"]))
                self.assertEqual(row["extra"],row["writes"]-ref["writes"])
                self.assertLessEqual(row["redundant_cases"],row["extra"])
                if k.isdigit():
                    self.assertEqual(row["reads"],n*(2+k.count("1")))
                else:
                    self.assertLessEqual(row["worst"],12+(k=="adaptive_permissions"))
                self.assertEqual(row["passed"]-row["full_equivalent"],
                                 row["differences"].get("network_signal_strength",0))
            full = data["one_omission"]["full"]
            for k,row in data["one_omission"].items():
                self.assertEqual(row["total"],ref["writes"])
                self.assertEqual(row["checks"],2*row["total"])
                self.assertEqual(row["writes"],full["writes"])
                self.assertEqual(row["saved"],full["reads"]-row["reads"])
                self.assertEqual(row["saved"],full["requests"]-row["requests"])
                self.assertEqual(row["excess_over_one_write"],2*row["pending_after_omission"])
                if k=="selective":
                    self.assertLessEqual(row["extra_worst"],6)
                    self.assertLessEqual(row["worst"],21)
            for row in [ref,*data["normal"].values(),*data["one_omission"].values()]:
                self.assertEqual(row["requests"],row["reads"]+row["writes"]+row["checks"])
                self.assertEqual(row["guarded_steps"],row["requests"]+row["total"])
                self.assertEqual(row["guard_violations"]+row["pending_final"]+row["worsened"],0)
                self.assertAlmostEqual(row["mean"],row["requests"]/row["total"])
