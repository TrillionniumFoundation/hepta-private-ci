from fractions import Fraction as Q
from unittest import TestCase
from . import fit as f


class Expanded(TestCase):
    def test_codes(self):
        self.assertEqual([f.name(i) for i in (0,255,256,1861,2396)],["M0","M255","T-1605","T0","T535"])

    def test_price(self):
        old=f.old
        costs=old.Price(Q(1),Q(0),1,Q(0),Q(0))
        who=old.Scenario("sizes","hidden",32,[(0,0)]*256,
                         dict(given_before=[0,0],given_after=[f.G,f.G],given_sent=[0,0]))
        source=[(0,0)]*2140+[(f.G//4,f.G//2)]
        for sign in (1,-1):
            table,_=f.schedule({"sizes_to_hidden":[source]*8},[who],{"sizes":Q(0),"hidden":Q(sign)},costs)
            self.assertEqual(table[0][-1],((f.G//(4 if sign>0 else 2))*sign-26*f.G)*f.S)
            self.assertEqual(table[0][256],-26*f.S*f.G)

    def test_first(self):
        table=[(0,0),(-7,8),(-2,4),(-2,4)]
        self.assertEqual(f.candidate(table,range(len(table))),["1/2","M2"])
        self.assertIsNone(f.candidate(table,range(1)))
