from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
from unittest import TestCase
from .readout import witness


class Scaling(TestCase):
    def test_exact(self):
        n = 0
        for var in product((-1,0,1),repeat=6):
            x = list(map(F,var[:2]))
            y = list(map(F,var[2:4]))
            a = list(map(F,var[4:]))
            for p in (F(1,1000),F(1,100),F(1,10),F(1),F(2)):
                primal,dual,e,scaled = witness(x,y,a,p)
                t = sum(k*v for k,v in zip(x,y))/(sum(k*k for k in x)+p)
                best = (sum((k*t-v)**2 for k,v in zip(x,y))+p*t*t)/4
                self.assertTrue(dual<=best<=primal)
                self.assertEqual(primal-dual,e)
                self.assertEqual(scaled*p,e)
                if e and p!=1:
                    self.assertEqual(scaled>=e,p<=1)
                n += 1
        self.assertEqual(n,3645)

    def test_summary(self):
        r = json.loads(Path(__file__).with_name("readout.json").read_bytes())
        self.assertEqual(r["counterexample"],["1/2","0","1/2","50"])
        self.assertEqual((r["checks"],r["timing_values"],r["predictions"]),(60,120,13650))
        self.assertLessEqual(r["max_primal_dual"],r["max_recorded"])
        self.assertLessEqual(r["max_recorded"],1.e-9)
        for k,v in r["rows"].items():
            self.assertEqual(len({tuple(q["hits"]) for q in v.values()}),1)
            self.assertFalse(any(q["changes"] for q in v.values()))
