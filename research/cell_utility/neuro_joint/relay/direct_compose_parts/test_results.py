from .report import read,TEACHERS
from fractions import Fraction as F
import unittest


class Check(unittest.TestCase):
    def test_scope(self):
        v = read()
        for d,n in (("airline",50),("retail",114)):
            panel = v["domains"][d]
            for name,item in panel["summary"].items():
                self.assertEqual(item["cases"],n*4)
                self.assertEqual(item["scored"],n*4)
                self.assertFalse(item["errors"])
            for split in ("train","held"):
                row = panel[split]["matched"]["/".join(TEACHERS)]
                self.assertEqual(row["tasks"],row["covered"])
                self.assertEqual(row["aligned"]["charged_trajectories"],row["tasks"]*12)
                self.assertEqual(row["aligned"]["task"],row["tasks"]*4)
                self.assertEqual(F(row["weights"]["extra"]["mean"]),F(row["totals"]["extra"],4*row["tasks"]))

    def test_order(self):
        for d,panel in read()["domains"].items():
            for split in ("train","held"):
                for study in ("matched","within","all_trials"):
                    for label,row in panel[split][study].items():
                        r = row["totals"]
                        self.assertEqual(r["pooled"],r["single"]+r["extra"])
                        self.assertEqual(r["extra"],r["whole_gain"]+r["fact_gain"])
                        self.assertEqual(r["unsolved"]+r["single"],r["n"])
                        self.assertLessEqual(r["pooled"],r["any_db"])
                        self.assertEqual(sum(v["n"] for k,v in row["strata"].items() if k.startswith("opening/")),r["n"])
