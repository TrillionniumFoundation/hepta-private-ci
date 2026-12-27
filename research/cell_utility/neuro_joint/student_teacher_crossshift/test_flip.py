from fractions import Fraction as F
from itertools import product
import unittest

from . import flip as f


class Drift(unittest.TestCase):
    def test_integer_readout(self):
        for a,b in product((1,2,3,9,27,500,80000),(0,1,2,3,9,80,70000)):
            self.assertEqual(f.odds(a,b),f.v.loss(a,b))

    def test_absolute_sign(self):
        raw={(1,1,1,0,0,0):4}
        self.assertEqual(f.posterior(raw,F(1,2)),{(1,1,1,1,1,1):8})
        other={(1,0,0,0,0,0):1}
        self.assertEqual(f.posterior(other,F(1,2)),{(1,0,0,0,0,1):2})

    def test_future_override(self):
        raw=(1,0,0,0,0,0)
        self.assertEqual(list(f.detail(raw)),[0]*8)
        self.assertEqual(f.weak(2,1,0,0),0)
