from fractions import Fraction as Q
from unittest import TestCase

from . import train as t,audit as v


class Tables(TestCase):
    def test_exact(self):
        keys=[0,1,7,8,9,42,t.a.N-1]
        data=t.encode(keys)
        self.assertEqual([j for j,b in enumerate(t.read(data)) if b],keys)
        self.assertRaises(ArithmeticError,t.encode,keys+keys)
        self.assertRaises(ArithmeticError,t.encode,[t.a.N])
        self.assertRaises(ArithmeticError,t.read,data[:-1]+bytes([3]))
        self.assertEqual(t.a.EPS,v.EPS)
        self.assertEqual(t.GRID,v.GRID)
        for v0 in (Q(0),Q(1),Q(1,3),Q(1,t.GRID),Q(12,13)):
            self.assertLessEqual(Q(t.floor(v0),t.GRID),v0)
            self.assertEqual(v.ceiling(v0),t.ceil(v0))
            self.assertGreaterEqual(Q(v.ceiling(v0),t.GRID),v0)
