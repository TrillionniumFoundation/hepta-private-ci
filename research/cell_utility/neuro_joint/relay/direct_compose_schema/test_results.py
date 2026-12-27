from fractions import Fraction as F
import unittest
from .report import read
from .codec import MODES,FORMATS
from .envelope import make


class Test(unittest.TestCase):
    def test_costs(self):
        data,clocks = read()
        for d,p in data.items():
            self.assertEqual(set(p["modes"]),set(MODES))
            for mode,v in p["modes"].items():
                payload = v["frames"]["payload"]
                self.assertEqual(sum(v["frames"].get("inner/"+m,0) for m in FORMATS),p["count"])
                if mode!="mixed":
                    self.assertLessEqual(p["modes"]["mixed"]["frames"]["payload"],payload+p["count"])
                for n,r in v["averages"].items():
                    self.assertEqual(F(r["warm"]),p["fixed"]+payload+F(p["setup"],int(n)))
                    self.assertEqual(F(r["cold"]),F(r["warm"])+F(v["install"],int(n)))
                t = clocks[d]["modes"][mode]
                for k in ("wall","cpu"):
                    parts = [t[x]["raw_ns"] for x in ("encode","copy","decode")]
                    totals = [sum(a[k] for a in entry) for entry in zip(*parts,strict=True)]
                    self.assertEqual(totals,[a[k] for a in t["total"]["raw_ns"]])
                    self.assertEqual(t["total"]["median_ns"][k],sorted(totals)[2])

    def test_rates(self):
        for domain in make().values():
            for condition in domain.values():
                for curve in condition.values():
                    self.assertEqual(curve[0]["above"],0)
                    self.assertTrue(all(a["above"]<b["above"] for a,b in zip(curve,curve[1:])))
