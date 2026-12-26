import unittest

import numpy as np

from hidden_edit import (RIDGE, adam, edit, lbfgs, loss, readout, reverse, scalar, scores,
                         start, sweep, vector)


def brute(roots, r, v, base):
    """Each interval is a separate least squares problem, with original vectors."""
    points = [-np.inf]+sorted(set(roots))+[np.inf]
    options = list(points[1:-1])
    for left, right in zip(points, points[1:]):
        active = roots <= left
        a = np.append(np.tile(v, int(active.sum())), np.sqrt(RIDGE))
        b = np.append((roots[active, None]*v-r[active]).ravel(), np.sqrt(RIDGE)*base)
        t = np.linalg.lstsq(a[:, None], b, rcond=None)[0][0]
        options.append(float(np.clip(t, left, right)))
    def value(t):
        return float(np.square(r+np.maximum(0., t-roots[:, None])*v).sum()+RIDGE*(t-base)**2)
    return min(map(value, options)), value


class TestDirect(unittest.TestCase):
    def setUp(self):
        rng = self.rng = np.random.default_rng(72)
        self.x = np.column_stack((rng.integers(2, size=(50, 4)), np.ones(50)))
        self.y = np.eye(4)[rng.integers(4, size=50)]
        self.base = start(5, 4, 4)

    def test_piecewise_against_lstsq(self):
        for n in range(21):
            for _ in range(10):
                roots = self.rng.integers(-4, 5, size=n)/3
                v = self.rng.normal(size=4)
                r, base = self.rng.normal(size=(n, 4)), self.rng.normal()
                optimum, value = brute(roots, r, v, base)
                self.assertAlmostEqual(optimum, value(scalar(roots, r@v, v@v, base)), places=9)
        self.assertEqual(scalar(np.array([1.]), np.array([0.]), 0., 1.3), 1.3)
        self.assertEqual(scalar(np.array([0.]), np.array([3.]), 1., 0.1), 0.)

    def test_readout_and_nullspace(self):
        x, y = self.x, self.y
        net, dim = readout(x, y, *self.base, np.eye(5)[:1])
        self.assertEqual(dim, 4)
        self.assertLess(abs(scores(np.eye(5)[:1], net)).max(), 1e-10)
        full = (np.eye(5), np.ones((6, 4)))
        anchors = np.vstack((np.zeros(5), np.eye(5)))
        fixed, dim = readout(x, y, *full, anchors)
        self.assertEqual(dim, 0)
        np.testing.assert_array_equal(full[1], fixed[1])

    def test_true_gradient(self):
        net = edit(self.x, self.y, self.base, 0)
        net[1][:] += .12
        value, grad = reverse(self.x, self.y, net, self.base)
        self.assertAlmostEqual(2*value, loss(self.x, self.y, net, self.base))
        for p, d in zip(net, grad):
            for idx in np.ndindex(p.shape):
                old, eps = p[idx], 1e-6
                p[idx] = old+eps
                plus = loss(self.x, self.y, net, self.base)
                p[idx] = old-eps
                minus = loss(self.x, self.y, net, self.base)
                p[idx] = old
                self.assertAlmostEqual((plus-minus)/(4*eps), d[idx], places=6)

    def test_descent_inputs(self):
        x, y, base = self.x, self.y, self.base
        copy = vector(base).copy()
        zero = edit(x, y, base, 0)
        fitted = edit(x, y, base, 3)
        self.assertLess(loss(x, y, fitted, base), loss(x, y, zero, base))
        for net in (adam(x, y, base, 32), lbfgs(x, y, base)[0]):
            self.assertTrue(np.isfinite(loss(x, y, net, base)))
        np.testing.assert_array_equal(vector(base), copy)
        with self.assertRaises(ValueError):
            sweep(x+0.1, y, zero, base)
