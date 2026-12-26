from decimal import Decimal,localcontext
from fractions import Fraction as Q
from unittest import TestCase

from . import certificate as c


class Tilt(TestCase):
    def test_rows(self):
        slope,slopes = c.prefix_slope()
        self.assertGreater(slope,0)
        self.assertEqual(len(slopes),8)
        for z in (38,55,95):
            q = 1-Q(z,256)
            for b,w in c.l.profiles():
                for i,code in enumerate(c.x.ALPHABET):
                    if not b[i]+w[i]:
                        continue
                    a = q*b[i]+(1-q)*w[i]
                    d = c.Q0*b[i]+(1-c.Q0)*w[i]
                    for rate in c.x.RATES:
                        u = Q(rate,256)
                        r = c.x.multiplier(rate,code)
                        # Equivalent rational form of the log-concavity statement.
                        t = (c.Q0-q)/(u-q)
                        self.assertEqual((1-t)*a/d+t*r,1)

    def test_exponential(self):
        with localcontext() as ctx:
            ctx.prec=80
            for v in (Q(1,700),Q(7,5),Q(27)):
                high = (1+v/c.EULER)**(-c.EULER)
                self.assertGreater(Decimal(high.numerator)/high.denominator,
                                   (-Decimal(v.numerator)/v.denominator).exp())
                n = c.upper(high)
                self.assertTrue(Q(n-1,c.UNIT)<high<=Q(n,c.UNIT))

    def test_worst(self):
        rows = c.bounds(458,Q(22),Q(1,3))
        self.assertEqual(Q(rows["B"]),458*sum(c.gain(z) for z in (0,8,32))/3)
        self.assertTrue(0<Q(rows["M"])<Q(rows["suffix"])<Q(rows["no_tilt"]))
        self.assertTrue(all(c.gain(z)>0 for z in range(38)))
        self.assertEqual(len(rows["rows"]),58)
