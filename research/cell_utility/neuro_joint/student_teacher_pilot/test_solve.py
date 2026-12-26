from fractions import Fraction as Q
from unittest import TestCase

from . import solve as s


class Price(TestCase):
    def test_round(self):
        for v in (Q(0),Q(1,3),Q(-1,3),Q(1,s.GRID),Q(1),Q(4567)):
            l,h=s.span(v,v)
            self.assertLessEqual(l,s.GRID*v)
            self.assertGreaterEqual(h,s.GRID*v)
            self.assertLessEqual(h-l,1)

    def test_interval(self):
        values={"hidden":[100,101]}
        rec=s.certificate(s.b.fixed(5,3),values)
        self.assertEqual(rec["coverage"]["paths"],32)
        lower,upper=rec["states"]["hidden"]["pilot"]
        self.assertLessEqual(lower,5*s.GRID)
        self.assertGreaterEqual(upper,5*s.GRID)
        self.assertRaises(ArithmeticError,s.certificate,("T","AL"),values)

    def test_signal(self):
        values,_=s.rates()
        self.assertGreater(values["hidden"][0],values["independent"][1])
        self.assertLessEqual(values["independent"][1],s.b.LEVEL*s.b.SCALE)
