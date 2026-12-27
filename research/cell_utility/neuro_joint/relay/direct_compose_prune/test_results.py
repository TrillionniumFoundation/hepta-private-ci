import unittest
from .dedup import BASES,RULES
from .report import read


class Test(unittest.TestCase):
    def test_cost(self):
        seals,results = read()
        for d,v in seals.items():
            for name in BASES:
                row = v[name]
                self.assertEqual(row["extra_filter_bytes"],0)
                self.assertEqual(row["stats"]["selected"]*3,row["matched_calls"])
                for rule,cost in row["filters"].items():
                    self.assertEqual(cost["checked"],row["stats"]["selected_calls"])
                    self.assertEqual(cost["checked"],cost["retained"]+cost.get("removed",0))
                    self.assertEqual(cost["triggered"],cost.get("fallback",0)+cost.get("applied",0))
                    self.assertLessEqual(cost["changed"],cost.get("applied",0))

    def test_bounds(self):
        _,results = read()
        for d,v in results.items():
            for base,panel in v["panels"].items():
                self.assertEqual(panel["all"]["n"],v["scope"]["valid"])
                self.assertEqual(panel["unsolved"]["db"],0)
                for row in panel.values():
                    self.assertEqual(row["unresolved"],0)
                    self.assertLessEqual(row["duplicate/extra"],row["any/extra"])
                    for rule in RULES:
                        self.assertLessEqual(row[rule+"/gain"],row["duplicate/extra"])
                        self.assertLessEqual(row[rule+"/db_gain"],row["duplicate/extra_db"])
                        self.assertEqual(row["score"]+row[rule+"/gain"]-row[rule+"/loss"],row[rule+"/score"])
                        self.assertEqual(row["db"]+row[rule+"/db_gain"]-row[rule+"/db_loss"],row[rule+"/db"])
