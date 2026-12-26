import itertools
import unittest
from fractions import Fraction

import numpy as np

from exact_pixel import optimum, raster


def brute(x, y, target):
    points = {Fraction(0), Fraction(1)}
    for a, b in zip(x, y, strict=True):
        d = abs(int(a) - int(b))
        points.update(Fraction(2 * i - 1, 2 * d) for i in range(1, d + 1))
    choices = [*points, *((a + b) / 2 for a, b in itertools.pairwise(sorted(points)))]

    def loss(w):
        return sum(
            ((int(a) * (1 - w) + int(b) * w + Fraction(1, 2)) // 1 - int(c)) ** 2
            for a, b, c in zip(x, y, target, strict=True)
        )

    return min(map(loss, choices))


class Pixel(unittest.TestCase):
    def test_tie_must_be_kept(self):
        x = np.array([0, 1], dtype="u1")
        y = x[::-1]
        target = np.ones_like(x)
        v, loss, _ = optimum(x, y, target)
        self.assertEqual((v, loss), (Fraction(1, 2), 0))
        for other in (Fraction(4999, 10000), Fraction(5001, 10000)):
            self.assertEqual(int(raster(x, y, other).sum()), 1)

    def test_small(self):
        for values in itertools.product(range(3), repeat=6):
            x, y, t = np.asarray(values, dtype="u1").reshape(3, 2)
            _, loss, _ = optimum(x, y, t)
            self.assertEqual(loss, brute(x, y, t))

    def test_mixed(self):
        rng = np.random.default_rng(419)
        for n in (1, 3, 7, 12):
            for _ in range(9):
                x, y, t = rng.integers(0, 22, size=(3, n), dtype="u1")
                _, loss, _ = optimum(x, y, t)
                self.assertEqual(loss, brute(x, y, t))
        for cols in ((255, 0, 0, 255, 130, 131), (3, 254, 251, 5, 211, 29)):
            x, y, t = np.array(cols, dtype="u1").reshape(3, 2)
            _, loss, _ = optimum(x, y, t)
            self.assertEqual(loss, brute(x, y, t))


if __name__ == "__main__":
    unittest.main()
