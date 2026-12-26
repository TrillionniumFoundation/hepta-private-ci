import unittest
from fractions import Fraction as F
from math import comb
from .run import lock,root
from .report import read


class ClockResults(unittest.TestCase):
    def setUp(self):
        self.d = read("decisions.json")
        self.r = read("results.json")

    def test_coverage(self):
        self.assertEqual(self.d["source"],lock())
        self.assertEqual(self.r["source"],lock())
        self.assertEqual(self.r["prior"],root(self.d))
        self.assertEqual(len(self.r["critical"]),self.d["sets"])
        self.assertLessEqual(self.d["sets"],self.d["boxes"])
        self.assertEqual(self.r["radii"]["0"]["sets"],1)
        self.assertEqual(self.r["radii"]["None"]["sets"],self.d["sets"])
        self.assertEqual(len(self.r["grid"]),27)
        self.assertEqual(len(self.r["single"]),3)
        for item in self.r["critical"]:
            shift = list(map(F,item["shift_us"]))
            width = max(shift)-min(shift)
            pinned = item["width_us"]
            self.assertLessEqual(pinned,width)
            self.assertLessEqual(width,pinned+F(1,2))
            self.assertEqual(width>pinned,item["strict"])

    def test_charges(self):
        self.assertEqual(self.r["anchor"]["net10"],1492)
        self.assertEqual(self.r["zero"]["success_delta"],1)
        self.assertEqual(self.r["zero"]["net10_delta"],10)
        any_order = self.r["arbitrary"]
        self.assertEqual(sum(h[2] for h in any_order["histogram"]),comb(152,5))
        for field in ("success_delta","net10_delta","cost_delta"):
            lo,hi = map(F,any_order[field])
            self.assertTrue(all(lo<=F(v[field])<=hi for v in self.r["critical"]))
        for v in self.r["critical"]:
            self.assertIn(v["switches_avoided"],(0,1))
            self.assertEqual(10*v["success_delta"]+v["switches_avoided"],v["net10_delta"])


if __name__=="__main__":
    unittest.main()
