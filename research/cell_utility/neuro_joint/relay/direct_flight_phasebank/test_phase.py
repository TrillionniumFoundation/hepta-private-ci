from fractions import Fraction as F
from itertools import permutations,product
from unittest import TestCase
from .phase import CounterState,picks,extrema,analyze,convolution,ticket,echoed


class Small(TestCase):
    def test_permute(self):
        rows = [(2,-4),(5,1),(-3,0),(2,4),(0,0)]
        for p in (F(1,3),F(2,3),F(1),F(3,7)):
            metrics = analyze(rows,p,0)
            for choice in picks(p,len(rows)):
                possible = [sum(r[k] for r,k in zip(v,choice)) for v in permutations(rows)]
                self.assertEqual(extrema(rows,choice.count(0)),(min(possible),max(possible)))
            mean = metrics["measures"][0][0]
            self.assertTrue(metrics["public_phase"][0]<=mean<=metrics["public_phase"][1])

    def test_independent(self):
        rows = [(1,3),(-2,5),(0,-1)]
        p = F(2,3)
        counts = convolution(rows,p)
        for k in counts:
            exact = sum(2**v.count(0) for v in product((0,1),repeat=3)
                        if sum(r[i] for r,i in zip(rows,v))==k)
            self.assertEqual(exact,counts[k])

    def test_dispute(self):
        for j,raw in ((1,b"\x01"),(0,b""),(0,b"\x01")):
            c = CounterState(F(1,3),0,3)
            with self.assertRaises(ValueError):
                c.select(j,raw)
            with self.assertRaises(ValueError):
                c.select(0,b"\x00")
        c = CounterState(F(1,3),1,3)
        c.select(0)
        with self.assertRaises(ValueError):
            c.select(0)
        with self.assertRaises(ValueError):
            echoed(ticket(1,3),b"",3)
        with self.assertRaises(ValueError):
            ticket(3,3)
