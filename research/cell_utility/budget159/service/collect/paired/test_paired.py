import json
from statistics import median
import unittest

from .bench import L,W,LOC,SHA,step


class Paired(unittest.TestCase):
    def test_first_crossings(self):
        for j,row in enumerate(W):
            for i,w in enumerate(row):
                if w<=0:
                    continue
                n=-(-L//w)
                for size in (n-1,n):
                    x=[0,0,0]
                    x[i]=size
                    got=step(x+[1,1])
                    self.assertEqual(got[j//2],(0 if j%2 else 2) if size==n else 1)
                    self.assertEqual(step(x+[0,2]),(0,2))
        self.assertIsNone(step([2**32-1,2**32-1,2,0,1]))
        self.assertIsNone(step([0,0,0,0,1]))

    def test_envelope(self):
        lower=810000000
        for row in W:
            self.assertGreater(min(row)+lower,0)
            self.assertLess((max(row)+lower)*229035,2**49)
        self.assertLess(L+lower*229035,2**49)

    def test_account(self):
        record=json.loads((LOC/"parity.json").read_bytes())
        self.assertEqual(record["source"],SHA)
        self.assertEqual(record["frames"],144576)
        self.assertEqual(record["edges"],{"0":325,"100":5,"101":5})
        for file in ("clocks.json","repeat.json"):
            x=json.loads((LOC/file).read_bytes())
            for k,v in x["totals"].items():
                self.assertEqual(len(v),10)
                self.assertEqual(median(v)/(x["loops"]*x["frames"]),x["ns_each"][k])
