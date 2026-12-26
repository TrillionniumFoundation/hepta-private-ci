from tempfile import TemporaryDirectory
import unittest

import numpy as np

from edit_pack import Batch, Compiled
from hidden_edit import edit, loss, reverse, start, vector
from test_hidden_edit import brute


class Folded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.kernel = Compiled(cls.tmp.name)

    def setUp(self):
        rng = self.rng = np.random.default_rng(135)
        template = rng.integers(2, size=(25, 65)).astype(float)
        template[:, -1] = 1
        self.x = template[rng.integers(25, size=101)]
        self.y = np.eye(5)[rng.integers(5, size=101)]
        self.prior = start(65, 5)
        self.batch = Batch.from_rows(self.x, self.y, True)

    def test_scalar(self):
        for n in range(15):
            for _ in range(12):
                roots = self.rng.integers(-2, 3, size=n)/3.
                count = self.rng.integers(1, 7, size=n)
                v = self.rng.normal(size=5)
                r = self.rng.normal(size=(n, 5))
                base = self.rng.normal()
                optimum, value = brute(np.repeat(roots, count), np.repeat(r, count, axis=0), v, base)
                point = self.kernel.scalar(roots, count*(r@v), count*(v@v), base)
                self.assertAlmostEqual(value(point), optimum, places=8)
        zeros = np.zeros(8)
        self.assertEqual(self.kernel.scalar(zeros, zeros, zeros, 0.6), 0.6)

    def test_gradient(self):
        net = self.batch.read(*self.prior)
        value, deriv = self.batch.reverse(net, self.prior)
        plain, ref = reverse(self.x, self.y, net, self.prior)
        self.assertAlmostEqual(value, plain, places=10)
        np.testing.assert_allclose(vector(deriv), vector(ref), atol=1e-10)
        for p, grad in zip(net, deriv):
            for j in range(24):
                ix = np.unravel_index(self.rng.integers(p.size), p.shape)
                eps, old = 1e-6, p[ix]
                p[ix] = old+eps
                a = loss(self.x, self.y, net, self.prior)
                p[ix] = old-eps
                b = loss(self.x, self.y, net, self.prior)
                p[ix] = old
                self.assertAlmostEqual((a-b)/(4*eps), grad[ix], places=6)

    def test_repeated_labels(self):
        x = np.ones_like(self.x)
        x[:, 1:64] = 0
        grouped = Batch.from_rows(x, self.y, True)
        self.assertEqual(len(grouped.x), 1)
        np.testing.assert_array_equal(grouped.labels[0], self.y.sum(0))
        estimate, _ = grouped.fit("direct3", self.prior, self.kernel)
        expected = edit(x, self.y, self.prior, 3)
        self.assertAlmostEqual(loss(x, self.y, estimate, self.prior),
                               loss(x, self.y, expected, self.prior), places=8)

    def test_surfaces(self):
        check = vector(self.prior).copy()
        for count in (1, 3):
            expected = edit(self.x, self.y, self.prior, count)
            net, _ = self.batch.fit(f"direct{count}", self.prior, self.kernel)
            self.assertAlmostEqual(loss(self.x, self.y, expected, self.prior),
                                   loss(self.x, self.y, net, self.prior), places=7)
        np.testing.assert_array_equal(vector(self.prior), check)
        with self.assertRaises(ValueError):
            Batch.from_rows(self.x, self.y*2, True)
        with self.assertRaises(ValueError):
            Batch.from_rows(self.x+0.01, self.y, True)
