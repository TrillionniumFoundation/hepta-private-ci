import unittest
from fractions import Fraction as F
from .rank import MODES
from .score import BASE
from .report import read


class Test(unittest.TestCase):
    def test_visibility(self):
        train,test = read()
        for d,t in train.items():
            self.assertNotEqual(t["stats"]["train"]["keys"],t["stats"]["held"]["keys"])
            for part in ("train","held"):
                v = t["stats"][part]["counts"]
                self.assertEqual(v["calls"],3*v["groups"])
                self.assertEqual(v["local/payload"],3*v["calls"])
                self.assertEqual(v["digest/payload"],35*v["calls"])
                self.assertEqual(v["exact_length"],4*v["calls"])
                self.assertEqual(v["reply"],v["calls"])
                self.assertEqual(sum(v["classes/"+str(i)] for i in (1,2,3)),v["groups"])
            self.assertEqual(test[d]["all"]["totals"]["groups"],t["stats"]["held"]["counts"]["groups"])
            for mode in MODES:
                m = t["models"][mode]
                self.assertEqual(m["n"],t["stats"]["train"]["counts"]["calls"])
                self.assertTrue(m["descent"]["converged"])
                self.assertEqual(t["chosen"][mode+"/changed"],0)

    def test_scoring(self):
        for domain in read()[1].values():
            for panel in domain.values():
                stats = panel["totals"]
                n = stats["groups"]
                self.assertEqual(stats["oracle"]+stats["all_fail"],n)
                self.assertEqual(stats["all_hit"]+stats["mixed"],stats["oracle"])
                for rule,value in panel["success"].items():
                    self.assertLessEqual(value,stats["oracle"])
                    self.assertEqual(F(panel["extra_call_ceiling"][rule]),F(value-panel["success"]["prior"],2*n))
                    for control in BASE:
                        if rule==control:
                            continue
                        wins,losses,lo,hi,change = panel["task_comparison"][rule][control]
                        self.assertEqual(change,value-panel["success"][control])
                        self.assertLessEqual(wins+losses,panel["tasks"])
                        self.assertTrue(-4<=lo<=hi<=4)
                        pairs = panel["pairs"]
                        self.assertEqual(pairs.get(rule+"/"+control+"/gain",0)-pairs.get(rule+"/"+control+"/loss",0),change)
                for mode in MODES:
                    self.assertEqual(panel["success"][mode+"_normal"],panel["success"][mode+"_gradient"])
