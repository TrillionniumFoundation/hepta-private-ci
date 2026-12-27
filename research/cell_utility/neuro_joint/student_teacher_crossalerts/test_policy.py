from fractions import Fraction as F
from unittest import TestCase

from . import policy as p


class Tests(TestCase):
    def test_coverage(self):
        self.assertEqual([len(p.GROUPS[k]) for k in ("one","two","three")],[3,18,6])
        data = [tuple(((j+t)%30,(j+t)%3) for t in range(3)) for j in range(24)]
        bank = p.rebuild(p.parts(data))
        self.assertEqual(len(bank),27)
        self.assertTrue(all(sum(x)==24 for x in bank.values()))

    def test_alert_boundary(self):
        self.assertEqual(p.decide((F(1,2),F(3,10),F(1,5))),(0,(0,1,1)))
        self.assertEqual(p.decide((F(1,2),F(2,5),F(1,10))),(0,(0,0,1)))
        self.assertEqual(p.decide((F(1,3),)*3),(0,(0,1,1)))

    def test_unobserved(self):
        skewed = p.cell.cell([(0,0)]*24)
        self.assertEqual(p.choices(skewed,7)[1],(F(1,3),)*3)
        self.assertEqual(p.decide(p.choices(skewed,7)[1])[1][1],1)
        self.assertEqual(p.decide(p.choices(skewed,7)[0])[1][1],0)
