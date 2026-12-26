from decimal import Decimal,localcontext
from fractions import Fraction as Q
from unittest import TestCase
from . import power as p


class Certified(TestCase):
    def test_log(self):
        with localcontext() as ctx:
            ctx.prec=70
            for x in (Q(1,2),Q(1),Q(1001,1000),Q(1025,1024),Q(75,44)):
                lo,hi=p.ln(x)
                ref=(Decimal(x.numerator)/Decimal(x.denominator)).ln()*p.LOG
                self.assertLessEqual(lo,ref)
                self.assertLessEqual(ref,hi)

    def test_upper(self):
        with localcontext() as ctx:
            ctx.prec=70
            for t in (0,1,400000,p.LOG//2,p.LOG*3,27*p.LOG,100*p.LOG):
                value=(-Decimal(t)/p.LOG).exp()*p.OUT
                limit=p.probability(-t)
                self.assertLessEqual(value,limit)
                self.assertLess(limit-value,Decimal("1.000001"))

    def test_signed(self):
        for n in (1,16,256,1024,4096):
            z=p.check_size(n,Q(99,100),Q(99,100))
            self.assertEqual(z[-1],n>=1024)
            self.assertEqual(z[0]<0,n>=1024)
            self.assertLessEqual(z[1],p.OUT//1024+1)
