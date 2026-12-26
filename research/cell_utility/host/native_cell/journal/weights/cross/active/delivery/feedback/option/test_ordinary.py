from fractions import Fraction
from itertools import product
import unittest

from .ordinary import charge, match, ordinary, paid, threshold, units


class Alternate(unittest.TestCase):
    def test_exact_count(self):
        items = [(3, 7), (2, 7), (1, 1), (2, 2)]
        for cap in range(9):
            expected = max(sum(v*on for (_, v), on in zip(items, flags))
                           for flags in product((0, 1), repeat=4)
                           if sum(n*on for (n, _), on in zip(items, flags)) == cap)
            self.assertEqual(match(items, cap)[0], expected)

    def test_no_reordering(self):
        inputs, group = (7, 11, 13, 19, 21, 49), tuple(range(8))
        for j in (3, 4, 5):
            self.assertEqual(ordinary(inputs, group, j),
                             sum(charge(inputs, group, j, None).values()))
            self.assertEqual(sum(charge(inputs, group, j, None, freeze=True).values()), 0)
            for q in (0, 1, 63):
                self.assertEqual(paid(group, inputs, j, q)-units(group, q),
                                 sum(charge(inputs, group, j, q).values()))
                self.assertEqual(sum(charge(inputs, group, j, q, freeze=True).values()),
                                 -units(group, q))
        self.assertEqual(ordinary(inputs, group, 5), 0)
        for mode in ("normal", "paid", "either"):
            self.assertEqual(threshold(inputs, group, 0, Fraction(10), mode), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
