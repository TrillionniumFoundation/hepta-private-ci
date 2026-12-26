from unittest import TestCase
from . import fit as f


class Cut(TestCase):
    def test_prior(self):
        model=f.s.seed()
        a,b=model["upper"]
        x,y=model["inverse"]
        means=[f.Q(a+3*b,4*f.s.D),f.Q(x+19*y,20*f.s.D)]
        self.assertEqual(f.first(means,[f.Q(1)]*2)["first"],1649)
        fast=f.first(means,[f.Q(9,10)]*2)
        self.assertLess(fast["first"],1649)
        self.assertFalse(fast["rows"][fast["first"]-1][-1])
