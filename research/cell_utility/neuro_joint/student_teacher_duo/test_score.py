from fractions import Fraction as Q
from unittest import TestCase

from . import score as s,audit as a


class Proof(TestCase):
    def test_factor(self):
        b=Q(1)
        m=Q(1,20)
        active=[20*10**12,21*10**12]
        prior=[10*10**12,11*10**12]
        for count in (2,5,6,20):
            sample=s.test([s.UNIT]*count,b,m)
            sample.update(average_x="1",omitted="0")
            x=s.transfer(sample,active,prior)
            self.assertEqual(x["passed"],2**count>40*(1+m)**count)
            payload=dict(proof=sample,frequencies=[[s.UNIT,0,count]],primary=x,
                         observed=dict(pairs=dict(four_local=dict(delta="1")),
                                       stats=dict(four=dict(within="1"),local=dict(within="0"))))
            self.assertEqual(a.verify(payload,active,prior,b,m)["passed"],x["passed"])
            sample["lower"]=str(Q(sample["lower"])+Q(1,s.GRID))
            with self.assertRaises(ValueError):
                a.verify(payload,active,prior,b,m)

    def test_negative(self):
        result=s.transfer(dict(lower="-1",positive=False),[2*10**12,3*10**12],[10**12,4*10**12])
        self.assertEqual(result["lower"],"-3/64")
        self.assertIsNone(result["improvement"])
        self.assertFalse(result["passed"])

    def test_zero(self):
        answer=s.test([0,-s.UNIT],Q(1),Q(0))
        self.assertFalse(answer["positive"])
        self.assertEqual(answer["lower"],"-1")
