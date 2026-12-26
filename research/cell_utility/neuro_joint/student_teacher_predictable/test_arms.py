from decimal import Decimal,localcontext,ROUND_FLOOR
from unittest import TestCase

from . import arms as x


class Intensity(TestCase):
    def test_enclose(self):
        with localcontext() as ctx:
            ctx.prec = 80
            for rate in x.RATES:
                for j in x.ALPHABET:
                    v = x.multiplier(rate,j)
                    exact = (Decimal(v.numerator)/Decimal(v.denominator)).ln()*x.UNIT
                    self.assertEqual(x.directed(v),exact.to_integral_value(rounding=ROUND_FLOOR))
        self.assertEqual(x.directed(x.F(1)),0)
        self.assertRaises(ArithmeticError,x.directed,x.F(0))

    def test_family(self):
        table = x.weights()
        self.assertEqual(table.shape,(7,5))
        self.assertGreater(table[0,0],0)
        self.assertTrue((table[1:,:4]>table[:-1,:4]).all())
        self.assertTrue((table[1:,4]<table[:-1,4]).all())
        self.assertRaises(ArithmeticError,x.multiplier,256,0)
        self.assertRaises(ArithmeticError,x.multiplier,248,4)
        self.assertGreater(x.TARGET,32*int(table.max()))

    def test_budget(self):
        self.assertEqual(x.a.BUDGET,960)
        self.assertEqual(x.F(48,x.a.BUDGET),x.F(1,20))
        for code in x.ALPHABET:
            self.assertEqual(x.multiplier(240,code),x.a.FACTORS[code])
