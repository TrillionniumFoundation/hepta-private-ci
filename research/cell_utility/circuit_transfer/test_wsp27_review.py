from fractions import Fraction as Q
import unittest

from wsp27_review import changes, count, mixture, score, change_formula


class Support(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(list(count(2, 3)[0].values()), [81, 47, 26])
        self.assertEqual(list(count(3, 2)[0].values()), [64, 38, 18])

    def test_alias(self):
        self.assertEqual(changes((0, 0), (1, 1)),
                         (-Q(1,100), -Q(127,100), [Q(99,100), -7]))
        self.assertEqual(changes((0, 0), (0, 1))[2], [0, 0])

    def test_piecewise(self):
        for n in (1, 2, 7, 13, 41):
            for i in range(n+1):
                a, b = mixture(i, n)
                self.assertEqual(score(b, 1)[0]-score(a, 1)[0], change_formula(Q(i, n)))
        self.assertEqual(change_formula(Q(5, 7)), 0)
        self.assertEqual(change_formula(Q(1, 2)), -Q(3, 20))

    def test_input(self):
        with self.assertRaisesRegex(ValueError, "atom"):
            score([1]*19, 1)
        with self.assertRaisesRegex(ValueError, "mixture"):
            mixture(2, 1)
