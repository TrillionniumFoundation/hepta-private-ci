from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import unittest


class Outcomes(unittest.TestCase):
    def test_panels(self):
        root = Path(__file__).parent
        lock = (root/"split.json").read_bytes()
        score = json.loads((root/"split_eval.json").read_bytes())
        self.assertEqual(sha256(lock).hexdigest(), score["selection"])
        source = json.loads(lock)
        for name, digest in source["sources"].items():
            self.assertEqual(sha256((root/name).read_bytes()).hexdigest(),digest)
        for route, n, target in (("old",11,((2,1,0),(5,3,1))),("early",10,((2,1,0),(3,2,1)))):
            for method,expected in zip(("ordinary","stable"),target,strict=True):
                count = feasible = strict = stable = 0
                for dom in ("airline","retail"):
                    self.assertEqual(len(score[dom]),6)
                    for model, arms in score[dom].items():
                        panel = arms[route]
                        room = panel["feasible"]
                        feasible += room["any"]
                        self.assertEqual(room["any"],sum(room["count_by_dimension"])>0)
                        self.assertEqual(F(room["area"])>0,room["count_by_dimension"][2]>0)
                        row = panel["models"][method]
                        prior = source[dom][model][route]["models"][method]
                        self.assertEqual(row["point"],prior["point"])
                        if any(map(F,prior["point"])):
                            v = list(map(F,prior["gains" if method=="ordinary" else "delete_one"]))
                            self.assertTrue(min(v)>=0 and v[2]>0)
                        a,b,c,d = map(F,row["gains"])
                        worst = list(map(F,row["delete_one"]))
                        self.assertEqual(row["passed"],min(a+b,d)>=0 and c>0)
                        self.assertEqual(row["strict"],min(a,b,d)>=0 and c>0)
                        self.assertEqual(row["stable"],min(worst)>=0 and worst[2]>0)
                        if model=="full_memory":
                            self.assertFalse(row["passed"])
                        count += row["passed"]
                        strict += row["strict"]
                        stable += row["stable"]
                self.assertEqual(feasible,n)
                self.assertEqual((count,strict,stable),expected)
