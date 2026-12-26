from fractions import Fraction as Q
from unittest import TestCase
from . import audit as a


class Information(TestCase):
    def test_equal(self):
        self.assertEqual(a.tradeoff(Q(1),Q(0)),a.R-1)
        self.assertEqual(a.tradeoff(Q(0),Q(1,20)),0)
        self.assertEqual(a.tradeoff(Q(1,2),Q(0)),a.R//4-1)
        self.assertEqual(a.tradeoff(Q(1),Q(1,4)),3*a.R//4-1)

    def test_limit(self):
        self.assertFalse(a.excluded(Q(1),Q(1,2),Q(1,2)))
        self.assertTrue(a.excluded(Q(1),Q(1,2),Q(1,3)))
        self.assertFalse(a.excluded(Q(1,2),Q(0),Q(1,4)))

    def test_profile(self):
        data=a.populations({k:[int(x==i) for x in range(8)] for i,k in enumerate(a.NAMES)})
        self.assertEqual(sum(v[0] for v in data.values()),4)
        self.assertEqual(a.affinity([0,100],[100,0]),0)
