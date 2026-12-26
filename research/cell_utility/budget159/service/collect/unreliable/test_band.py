import json
from pathlib import Path
from fractions import Fraction as F
import unittest
from .fixed import envelope,knapsack,summary,menu
from .risk import moments,LEVELS,FULL,cantelli
from ...support import margin
from .band import N,B,BANDS,D,MASS,size,admit,evaluate,conditional,prefix,suffix

HERE=Path(__file__).resolve().parent


class LearnPrice(unittest.TestCase):
    def test_inputs(self):
        rows=menu()
        for p in LEVELS:
            selected=[row for row in rows if margin(*row[1:3],p)>0]
            self.assertEqual(summary(selected),moments(p))
        self.assertEqual(len(rows),116)
        self.assertEqual(size(237),116)
        self.assertEqual(size(238),84)
        self.assertEqual(len(admit(size(N))),15)
        self.assertEqual(sorted(size(j) for j in range(N+1)),
                         [size(j) for j in range(N,-1,-1)])
        for j in (-1,N+1,True,F(1)):
            self.assertRaises(ValueError,size,j)

    def test_fractional(self):
        pairs=[(F(1),5),(F(-1),2),(F(8),1)]
        self.assertEqual(knapsack(pairs,F(5,2)),F(-3,5))
        self.assertEqual(knapsack(pairs,F(29,4)),F(20,29))
        self.assertRaises(ValueError,knapsack,pairs,9)

    def test_rounding(self):
        first=summary(menu()[:35])
        self.assertTrue(MASS-10**9<sum(prefix(N))<=MASS)
        self.assertTrue(MASS-10**9<sum(suffix(N))<=MASS)
        for end,k in BANDS:
            second=summary(menu()[:k])
            for e in (0,end-1,261):
                for z in (142,254,257,290):
                    stats=[(N-e)*p+e*q+(B-N-z)*x+z*y
                           for p,q,x,y in zip(*first[:2],*second[:2])]
                    value=cantelli(*stats)[1]
                    self.assertEqual(conditional(N,first,second,e,[(z,1)]),-(-D*value//1))

    def test_separation(self):
        a=json.loads((HERE/"band.json").read_bytes())
        f=json.loads((HERE/"fixed.json").read_bytes())
        self.assertEqual(json.loads(json.dumps(evaluate())),a)
        self.assertEqual(envelope(220000),f)
        self.assertLess(a["joint_upper"]*20,D)
        self.assertGreater(f["joint_lower"]*20,D)
        self.assertLess(a["expected_arrivals_ceiling"],191000)
