from fractions import Fraction as Q
from unittest import TestCase

from . import coupling as c


class Dual(TestCase):
    def test_thresholds(self):
        for n in (3,5,8):
            for r in range(1,n+1):
                accepted=[v.bit_count()>=r for v in range(1<<n)]
                value=c.cover(accepted,n)
                self.assertEqual(Q(value["total"]),Q(n,r))
        self.assertRaises(ArithmeticError,c.cover,[False,True,False,False],2)

    def test_previous(self):
        prior=[]
        for word in range(65536):
            a,b,d,e=((word&((1<<k)-1)).bit_count() for k in (5,6,11,15))
            prior.append(a>=2 or (b>=1 and d>=2 and e>=3))
        self.assertEqual(c.cover(prior,16)["total"],"21/4")
        self.assertEqual(c.cover([not v for v in reversed(prior)],16)["total"],"16/13")
