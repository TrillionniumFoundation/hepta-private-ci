from fractions import Fraction as F
from types import SimpleNamespace
import unittest
import numpy as np

from score import counts, metrics


class TestReporting(unittest.TestCase):
    def test_counts_and_macro(self):
        a = SimpleNamespace(y=np.array([0,1,0,0,2]), group=np.array([0,0,1,1,1]))
        tally = counts(a, [np.array([1,1,0,1,0]), np.array([0,2,0,0,2])])
        self.assertEqual(tally, [[2,2,1,1,0],[4,2,3,1,1]])
        self.assertEqual(metrics(tally), [F(7,12), F(1,2), F(5,8)])

    def test_conditional_denominator(self):
        self.assertEqual(metrics([[1,0,1,0,0], [0,2,0,1,0]]), [F(3,4),F(1,2),F(1)])
