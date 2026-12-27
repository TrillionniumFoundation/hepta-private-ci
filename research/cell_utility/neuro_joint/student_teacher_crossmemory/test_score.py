from collections import Counter
from fractions import Fraction as F
from unittest import TestCase
from . import score


class Limits(TestCase):
    def test_strict(self):
        case = {0:(None,Counter({0:4,2:1}),Counter({0:F(4,5),2:F(1,5)}),None)}
        limits = score.ceiling(case)
        self.assertEqual(limits["savings"],0)
        self.assertEqual(limits["first_useful_above"],4)

    def test_separation(self):
        case = {0:(None,Counter({0:4}),Counter({0:F(4,5)}),None),
                1:(None,Counter({2:1}),Counter({2:F(1,5)}),None)}
        self.assertEqual(score.ceiling(case)["savings"],F(4,5))
        self.assertEqual(score.ceiling(case)["profile"]["tp"],1)
