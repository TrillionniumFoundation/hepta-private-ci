from fractions import Fraction as Q
from unittest import TestCase
from . import verify as v


class Anchor(TestCase):
    def test_reflection(self):
        row=[0]*(2*v.R+1)
        row[v.R-1]=v.S
        life=v.history([row,row],1)
        for j,pair in enumerate(life):
            exact=sum(Q(v.Q0,v.D)**i for i in range(j))
            self.assertTrue(pair[0]<=exact*v.G<=pair[1])

    def test_reach(self):
        series=[[min(n,4)*v.G]*2 for n in range(63)]
        for k in range(7):
            case=v.switch(k,series)
            self.assertEqual(case["largest_upper"],(4+k)*v.G)
