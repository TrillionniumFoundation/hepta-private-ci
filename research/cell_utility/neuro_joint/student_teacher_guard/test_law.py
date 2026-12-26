from fractions import Fraction as F
from unittest import TestCase

from . import law


class Law(TestCase):
    def test_atom_proportions(self):
        self.assertEqual(law.fields(0)[0,0,0]*24,law.z.DEN*7)
        for n in (1,2,3):
            self.assertEqual(law.fields(n)[0,0,0]*2**n,law.z.DEN)
            self.assertEqual(law.fields(n).total(),law.z.DEN)

    def test_interpolation(self):
        pop = object.__new__(law.Population)
        pop.blind = (0,100)
        pop.worst = (100,0)
        pop.color = [(100,100)]*4
        self.assertEqual(pop.table(128,1,F(1,4)),(F(5,8),F(3,4)))
        self.assertEqual(pop.table(0,3,1),(1,0))
