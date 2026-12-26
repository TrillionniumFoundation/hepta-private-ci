from fractions import Fraction as Q
from itertools import product
from unittest import TestCase
from . import bounds as a


class Correlation(TestCase):
    def test_rate(self):
        self.assertEqual(a.bracket(lambda q:Q(1,100)-q),dict(positive=9999999,nonpositive=10000000))
        self.assertEqual(a.witness()["realized"],"-1/16")

    def test_scale(self):
        for name in a.KINDS:
            limit=a.amplitude(name,458)
            self.assertGreater(limit,1)
            for fn in (a.copying,a.conditional):
                self.assertEqual(fn(Q(0),Q(60),Q(61),Q(1,100),limit),Q(60,6400))
                self.assertLess(fn(Q(1),Q(60),Q(61),Q(1,100),limit),0)

    def test_residual(self):
        p=Q(3,4)
        rho=Q(1,5)
        mu=2*p-1
        horizon=6
        residual=Q(0)
        adjusted=Q(0)
        for sequence in product((-1,1),repeat=horizon):
            chance=p if sequence[0]==1 else 1-p
            for u,v in zip(sequence,sequence[1:]):
                chance*=rho*int(u==v)+(1-rho)*(p if v==1 else 1-p)
            start=next((i for i,x in enumerate(sequence) if x<0),horizon)
            flags=[int(start<t<=start+2) for t in range(horizon)]
            residual+=chance*sum(u*(x-mu) for u,x in zip(flags,sequence))
            adjusted+=chance*sum((flags[t]-flags[t-1])*(sequence[t-1]-mu)*
                                 sum(rho**k for k in range(1,horizon-t+1)) for t in range(1,horizon))
        self.assertEqual(residual,adjusted)
        self.assertLessEqual(abs(adjusted),2*rho/(1-rho))
