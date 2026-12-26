from fractions import Fraction as Q
from unittest import TestCase

from . import tree as b,audit as a


class Verify(TestCase):
    def test_recursion(self):
        p=Q(39,100)
        q=Q(4,100)
        for price in (Q(0),Q(1024)):
            policy,value=b.optimize(int(p*b.SCALE),int(q*b.SCALE),price)
            self.assertEqual(a.optimum(p,q,price),value)

    def test_reject(self):
        self.assertRaises(ValueError,a.paths,("T","AL"))
