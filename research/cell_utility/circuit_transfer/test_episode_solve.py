import unittest
import numpy as np

from episode_solve import TOL, cg, fit, grad, maximum, rank, solve_bp, withdrawal


class SolveTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(26)
        self.blocks = [(rng.normal(size=(n, 7)), rng.normal(size=(n, 5)))
                       for n in (1, 3, 2, 20, 4)]
        self.x, self.y = (np.vstack(x) for x in zip(*self.blocks, strict=True))

    def test_batch_inverse(self):
        v, p, a, b = fit(self.blocks, "inverse")
        w = v[-1][0]
        self.assertLess(maximum(a@p-np.eye(len(a))), 1e-12)
        self.assertLess(maximum(a@w-b), 1e-12)
        old_p, old_w = rank(self.x, self.y, p, w, -1)
        self.assertLess(maximum(old_w), 1e-12)
        self.assertLess(maximum(old_p-np.eye(len(a))/4), 1e-12)
        self.assertLess(withdrawal(self.blocks, {"inverse": (v, p, a, b)})["max_residual"], 1e-11)

    def test_ill_posed_removal(self):
        with self.assertRaises(np.linalg.LinAlgError):
            rank(np.eye(5), np.ones((5, 1)), np.eye(5), np.zeros((5, 1)), -1)

    def test_bound(self):
        direct, _, a, b = fit(self.blocks, "factor")
        v = direct[-1][0]
        approx, n = solve_bp(self.x, self.y, np.zeros_like(v))
        self.assertLess(maximum(a@approx-b), TOL)
        self.assertLessEqual(n, 256)
        rng = np.random.default_rng(3)
        w = v+rng.normal(size=v.shape)*0.001
        residual = np.linalg.norm(a@w-b)
        loss = lambda t: np.sum((self.x@t-self.y)**2)+4*np.sum(t*t)
        self.assertLessEqual(np.linalg.norm(w-v), residual/4)
        self.assertLessEqual(loss(w)-loss(v), residual**2/4)

    def test_gradient(self):
        w = np.ones((7, 5))
        g = grad(self.x, self.y, w)
        for i in range(7):
            d = np.zeros_like(w)
            d[i, i%5] = 1e-5
            half = lambda t: np.sum((self.x@t-self.y)**2)/2+2*np.sum(t*t)
            self.assertAlmostEqual((half(w+d)-half(w-d))/2e-5, g[i, i%5], places=6)

    def test_zero_and_limit(self):
        w = np.zeros((3, 2))
        v, n = cg(w, lambda t: t, lambda t: t)
        self.assertEqual(n, 0)
        v, n = cg(w, lambda t: t-1, lambda t: t, 0)
        self.assertEqual(n, 0)
        self.assertTrue((v == 0).all())


if __name__ == "__main__":
    unittest.main()
