from fractions import Fraction as F
import json
import os
import unittest
import capacity_score as s
from diversity_data import Panel


class TestCapacityScore(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(s.worst({-200:F(1,100),-20:F(1,10),10:F(89,100)}),F(-28,100))
        self.assertEqual(s.worst({199:F(1)}),F(199,200))
        self.assertRaises(ValueError,s.worst,{-1:F(1,100)})

    def test_quota(self):
        p = Panel("small",(1,2),("a","b"),(((0,1),(0,1)),((0,10),(1,40))))
        x = s.metric(p,{(0,0):[0,1]},[[(1,1),(10,1)]],"risk")
        self.assertEqual((x["wins"],x["calls"],x["worst"]),(F(1,2),25,F(-1,20)))
        for f in ([(1,2)],[(1,1),(1,1)],[(0,1),(10,1)],[(1,False),(10,2)]):
            self.assertRaises(ValueError,s.metric,p,{(0,0):[0,1]},[f],"risk")

    def test_comparisons(self):
        for view in json.loads((s.HERE/"capacity_score.json").read_bytes()).values():
            a = view["scores"]
            self.assertEqual(F(a["stop"]["J"]),F(-1,100))
            for name,u in a.items():
                self.assertEqual(F(u["J"]),F(u["mean"])+F(u["worst"])/4-
                                 F(1,100)-F(u["retries"],100*view["failures"]))
            self.assertEqual(view["passed"],{c:F(a["risk"]["J"])>F(a[c]["J"]) for c in s.CONTROLS})

    @unittest.skipUnless(os.getenv("MATRIX"),"published outcome matrix")
    def test_exact(self):
        r,u = s.evaluate(os.environ["MATRIX"])
        for path,data in (("capacity_score",r),("capacity_upper",u)):
            self.assertEqual(json.loads((s.HERE/(path+".json")).read_bytes()),
                             json.loads(json.dumps(data,default=str)))
