from collections import Counter
from fractions import Fraction as F
from itertools import product
from unittest import TestCase

from . import menu


class Checks(TestCase):
    def test_rank_probability(self):
        for m in range(1,6):
            counts = Counter()
            scans = 0
            for names in product(range(4),repeat=m):
                counts[min(names)] += 1
                scans += names.index(0)+1 if 0 in names else m
            self.assertEqual(tuple(F(counts[i],4**m) for i in range(4)),menu.rank_mass(m))
            self.assertEqual(F(scans,4**m),4*(1-F(3,4)**m))

    def test_not_an_offer(self):
        for bad in (0,-1,True,F(3,2)):
            with self.assertRaises(ValueError):
                menu.rank_mass(bad)

    def test_ordering(self):
        mock = tuple(((i,F(1)),) for i in range(4))
        cost,order = menu.request(mock,[3,0,2,2],menu.rank_mass(2))
        self.assertEqual(order,(1,2,3,0))
        self.assertEqual(cost,menu.b.FEE + F(19,16))
