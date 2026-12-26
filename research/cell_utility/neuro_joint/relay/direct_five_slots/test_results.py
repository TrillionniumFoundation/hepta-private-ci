from math import comb
from fractions import Fraction as F
import unittest
from .run import lock,root
from .report import read
from .slots import HOUR


class Results(unittest.TestCase):
    def setUp(self):
        self.decisions = read("decisions.json")
        self.report = read("results.json")

    def test_source(self):
        self.assertEqual(self.decisions["source"],lock())
        self.assertEqual(self.report["source"],lock())
        self.assertEqual(self.report["prior"],root(self.decisions))

    def test_histograms(self):
        for key,n in (("uniform",comb(152,5)),("rolling",152)):
            d = self.report[key]
            self.assertEqual(sum(v[2] for v in d["histogram"]),n)
            self.assertEqual(n,d["total"])
            self.assertEqual(root(d["histogram"]),d["digest"])
            for col,k in enumerate(("solved","net10")):
                values = d["histogram"]
                t = d["threshold"][col]
                self.assertEqual(sum(v[2] for v in values if v[col]>t),d[k]["better"])
                self.assertEqual(sum(v[2] for v in values if v[col]==t),d[k]["equal"])
                self.assertEqual(F(sum(v[2]*v[col] for v in values),n),F(d[k]["mean"]))

    def test_controls(self):
        controls = self.report["controls"]
        for n,s in controls.items():
            self.assertEqual(s["deviations"],int(n))
            self.assertEqual(s["changed"],5-int(n))
        for mode,p in self.report["response"].items():
            self.assertEqual(sum(p["width_by_match"].values()),HOUR)
            self.assertLessEqual(p["wins_static_us"]+p["ties_static_us"],HOUR)
            for lag,v in p["grid"].items():
                s = v["summary"]
                self.assertEqual(s["request"],440)
                self.assertEqual(s["on_time"]+s["late"]+2*s["lost"],440)
                self.assertLessEqual(s["deviations"],10)
                if lag=="None":
                    self.assertTrue(all(s[k]==val for k,val in controls["5"].items()))
            for item in p["matched"].values():
                for k in ("solved","net10"):
                    self.assertEqual(sum(item[k][field] for field in ("better","worse","equal")),item["total"])


if __name__=="__main__":
    unittest.main()
