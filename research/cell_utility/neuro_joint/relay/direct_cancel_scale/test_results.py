from unittest import TestCase
import json
from .run import HERE,lock
from .counts import tag,PREFIXES,CELLS,ORDERS,ARMS
from .replay import GROUPS,PRICE


class Test(TestCase):
    def test_training(self):
        r = json.loads((HERE/"fit.json").read_bytes())
        self.assertEqual(r["source"],lock())
        for o in ORDERS:
            for panel in ("full","0","1"):
                last = 0
                for m in PREFIXES:
                    prior = 0
                    for n in CELLS:
                        d = r["training"]["cases"][tag(o,m,n)][panel]
                        self.assertGreaterEqual(d["unique"],last)
                        self.assertEqual(d["unique"],sum(d["multiplicities"]))
                        self.assertEqual(d["counted"],sum((i+1)*v for i,v in enumerate(d["multiplicities"])))
                        self.assertTrue(prior<=d["counted"]<=d["reads"])
                        self.assertLessEqual(d["active"],min(n,m))
                        self.assertEqual(d["wire"]["dense"],92*(n-1))
                        self.assertLess(d["dense_max"],65536)
                        if n==1:
                            last = d["unique"]
                            self.assertEqual(d["counted"],last)
                        else:
                            self.assertEqual(d["unique"],last)
                        prior = d["counted"]

    def test_scoring(self):
        r = json.loads((HERE/"results.json").read_bytes())
        select = json.loads((HERE/"selection.json").read_bytes())
        self.assertEqual(r["training"],select["training"])
        self.assertEqual(r["choice"],select["choice"])
        self.assertEqual(r["choice"]["forecasts"],90*1013*len(ARMS))
        cases = r["evaluation"]["cases"]
        self.assertEqual(len(cases),90)
        for o in ORDERS:
            for m in PREFIXES:
                for n in CELLS:
                    for g in GROUPS:
                        row = cases[tag(o,m,n)][g]
                        center = cases[tag(o,m,1)][g]["metrics"]["central"]
                        self.assertEqual(row["metrics"]["central"][:4],center[:4])
                        for a,v in row["metrics"].items():
                            self.assertEqual(sum(v[7]),row["accounts"])
                            self.assertEqual(v[8] is None,m==21)
                            self.assertEqual(v[9] is None,n==1)
                            for x in v[8:]:
                                if x is not None:
                                    self.assertEqual(sum(x[1:]),row["accounts"])
                            if v[4] is not None:
                                self.assertLessEqual(abs(v[5]-v[6]-round(PRICE*v[4]*10**12)),1)
                            if m==333:
                                self.assertEqual(v[:8],cases[tag(0,m,n)][g]["metrics"][a][:8])