import unittest

import numpy as np

from transfer import (
    ETA, independent, lottery, moment, needed_contamination, optimal, probabilities,
    profile, regret, robust, robust_lottery,
)


class TransferTest(unittest.TestCase):
    def test_impossible_reverse_success(self):
        a, b = [1, 1, 0], [0, 1, 0]
        p = probabilities(a, b)
        np.testing.assert_allclose(p, [1/3, 0, 1/3, 1/3])
        self.assertEqual(optimal(p), 0.)
        self.assertGreater(optimal(independent(p)), 0.)
        self.assertGreater(profile(a, b)["cost_of_independence"], 0.)

    def test_joint_and_lottery_loss_are_distinct(self):
        p = np.array([.4, .1, .2, .3])
        for w in (0., 1.):
            self.assertEqual(moment(p, w), lottery(p, w))
        self.assertLess(moment(p, .5), lottery(p, .5))

    def test_ambiguity_and_optimality(self):
        g = np.random.default_rng(185)
        grid = np.linspace(0., 1., 2001)
        for p in [*np.eye(4), *g.dirichlet(np.ones(4), 12)]:
            self.assertLessEqual(moment(p, optimal(p)), moment(p, grid).min()+1e-10)
            for rho in (0., .01, .25, .5, 1.):
                w, gap = robust(p, rho)
                u, single = robust_lottery(p, rho)
                vertices = (1-rho)*p + rho*np.eye(4)
                array = np.array([regret(q, grid) for q in vertices])
                self.assertLessEqual(gap, array.max(0).min()+1e-10)
                def compare(q, x):
                    best = min(moment(q, 0.), moment(q, 1.))
                    return np.log(lottery(q, x) / best) / ETA
                curves = np.array([compare(q, grid) for q in vertices])
                self.assertLessEqual(single, curves.max(0).min()+1e-10)
                for random_law in g.dirichlet(np.ones(4), 8):
                    q = (1-rho)*p + rho*random_law
                    self.assertLessEqual(regret(q, w), gap+1e-10)
                    self.assertLessEqual(compare(q, u), single+1e-10)
                    self.assertLessEqual(needed_contamination(p, q), rho+1e-10)
                if rho == 1.:
                    self.assertAlmostEqual(w, .5)
                    self.assertAlmostEqual(u, .5)

    def test_invalid_input(self):
        for invalid in ([], [0.2], [2], [np.nan]):
            with self.assertRaises(ValueError):
                probabilities(invalid, invalid)
        for invalid in ([1, 0, 0, 1], [1, 0, 0], [1, -1, 0, 1], [np.nan]*4):
            with self.assertRaises(ValueError):
                optimal(invalid)
        for policy in robust, robust_lottery:
            with self.assertRaises(ValueError):
                policy([1, 0, 0, 0], 1.1)


if __name__ == "__main__":
    unittest.main()
