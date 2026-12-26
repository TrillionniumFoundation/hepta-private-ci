from fractions import Fraction as Q
from unittest import TestCase
from . import price as p


class Money(TestCase):
    def test_rates(self):
        for step in (1024,16384):
            for n in (16,4096):
                point=p.tested(n,Q(99,100),step)
                self.assertLessEqual(p.rate(n,Q(99,100),point,step,False),Q(1,1024))
                self.assertEqual(point<0,n==4096)

    def test_off(self):
        model=p.v.read("fit")["results"]["1024"]["model"]
        tariffs={75:Q(2),90:Q(3)}
        case=p.decide(model,256,64,0,Q(1000000),tariffs)
        self.assertEqual(case,{75:p.g.OFF,90:p.g.OFF})
        self.assertEqual(p.risks(model,256,0,p.g.OFF),(0,0))
