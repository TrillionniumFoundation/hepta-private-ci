from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations_with_replacement
from math import prod
from pathlib import Path
import json
import unittest

from root_envelope import (MEAN,TAIL,DEFAULT,THRESHOLD,UNIT,extreme,scaled,
                           factor,pinned,extract)
from root_envelope_check import verify
from root_fee_order import exercise,ordered

HERE = Path(__file__).resolve().parent


class RootStudy(unittest.TestCase):
    def test_dispersion(self):
        # Enumerate small signed samples without imposing the extremizer.
        seen = 0
        for n in range(1,7):
            for values in combinations_with_replacement(range(-2,3),n):
                signs = dict(positive=sum(x>0 for x in values),zero=values.count(0),
                             negative=sum(x<0 for x in values))
                shape = extreme(n,sum(values),signs)
                support = sorted(x for x,k in shape.items() for _ in range(k))
                self.assertEqual(sum(values),sum(support))
                for i in range(n):
                    self.assertLessEqual(sum(support[:i]),sum(values[:i]))
                seen += 1
        self.assertEqual(seen,461)

    def test_factors(self):
        for lower,menu,values in [(-2,MEAN,(-2,-1,0,1,1,2)),(0,TAIL,(0,0,F(1,8),1))]:
            for j in (1,5,9):
                u = F(j,10)
                exact = sum(prod(factor(x,c,lower,u) for x in values) for c in menu)/len(menu)
                self.assertEqual(scaled(Counter(values),lower,menu,u),int(UNIT*exact))

    def test_invalid_moments(self):
        for s,v in [((0,0,2),1),((1,0,1),0),((1,1,0),2),((1,0,0),2),
                    ((1,-1,2),1),((True,0,1),1)]:
            with self.assertRaises(ValueError):
                extreme(2,v,dict(zip(("positive","negative","zero"),s)))
        for v in (-1,3,1.0):
            with self.assertRaises(ValueError):
                extreme(2,v)

    def test_perturbations(self):
        raw = (DEFAULT/"STATISTICS.public.json").read_bytes()
        report = json.loads((HERE/"root_envelope.json").read_bytes())
        self.assertEqual(verify(report,raw)["crossing_values"],20)
        for key,val in [("lower","1/10000"),("e_scaled",[10**16,0]),
                        ("signs",dict(negative=1,positive=1,zero=32766)),
                        ("limiting_atoms",[["0",32768]])]:
            copy = deepcopy(report)
            copy["coordinates"]["b17"]["learned"][key] = val
            with self.assertRaises(ValueError):
                verify(copy,raw)
        with self.assertRaises(ValueError):
            verify(report,raw+b" ")

    def test_source(self):
        rec = pinned(DEFAULT)
        self.assertEqual(len(list(extract(*rec))),10)
        rec[1]["coordinates"][0]["alpha"] = "1/1000"
        with self.assertRaises(ValueError):
            list(extract(*rec))

    def test_threshold(self):
        report = json.loads((HERE/"root_envelope.json").read_bytes())
        for k,v in report["coordinates"].items():
            for row in v.values():
                x,y = row["e_scaled"]
                self.assertGreaterEqual(x,THRESHOLD*UNIT)
                self.assertLess(y,THRESHOLD*UNIT)
                self.assertEqual(F(row["lower"])>0,k!="b17")

    def test_fee_edges(self):
        self.assertTrue(ordered({0:1,1:-1, F(3,2):1}))
        self.assertTrue(ordered({0:1,1:-1,2:1}))
        self.assertFalse(ordered({0:1,1:-1,3:1}))
        self.assertFalse(ordered({0:2,F(1,2):-1}))
        self.assertEqual(exercise()["example"]["J_gain"],"-1/40")
