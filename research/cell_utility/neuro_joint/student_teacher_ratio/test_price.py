from fractions import Fraction as Q
from unittest import TestCase
from . import price as s


class Pricing(TestCase):
    def test_policy(self):
        model=dict(score=[-2048,2048],upper=[s.p.M//2,s.p.M])
        paid={75:Q(1),90:Q(2)}
        a=s.levels(model,0,1024,64,Q(0),paid)
        self.assertLess(a[75],a[90])
        self.assertLess(a[90],0)
        b=s.levels(model,0,1024,64,Q(4096),paid)
        self.assertEqual((b[75],b[90]),(s.OFF,a[90]))
        c=s.levels(model,25,1024,64,Q(0),paid)
        self.assertEqual(c[90],s.OFF)

    def test_no_admission(self):
        self.assertEqual(s.risks(None,5,100,s.OFF),(0,0))
