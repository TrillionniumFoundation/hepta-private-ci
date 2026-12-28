from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

import hybrid as h
from ..hidden_clustering.test_protocol import training
from ..hidden_clustering import reference
from ..hidden_federated import wire as w
from . import check, harness, local, moments


class Truncation(unittest.TestCase):
    def test_sums_exactly_recover_initial_codes(self):
        x, y, _ = training(447)
        groups = np.arange(len(y)) % 3
        packet = local.initial(x, y, groups, "normal", 71)
        sums = packet[-97*30:].reshape(97, 30)
        target = reference.public_code(y, groups, 71)
        np.testing.assert_allclose(sums @ moments.codebook(71), x.T @ target, atol=1e-10)
        np.testing.assert_allclose(moments.hidden(packet, "zero", 71)[0],
                                   np.linalg.solve(x.T @ x+np.eye(97), x.T @ target), atol=1e-10)

    def test_normal_integral_and_degenerate_directions(self):
        mu, sd = .7, 1.2
        mean = np.array([[mu, 1.]])
        cov = np.diag([sd**2, 0.])
        b = np.array([[1., 1., 1., 0.], [.3, .3, .3, .3]])
        sign = np.array([[1., -1., 0., 1.]])
        actual = moments.truncated(mean.T, np.ones(1), mean, cov, sign, b)
        def value(z, row, col):
            x = mu+sd*z
            t = (max(x+.3, 1.), min(x+.3, -1.), x+.3, 1.)[col]
            return (x if row == 0 else 1.)*t*np.exp(-.5*z*z)/np.sqrt(2*np.pi)
        for i in range(2):
            for j in range(4):
                integral = quad(value, -12, 12, args=(i, j), points=[0., -2/sd])[0]
                self.assertAlmostEqual(actual[i, j], integral, places=10)

    def test_point_mass_counterexample(self):
        left, right = check.counterexample()
        for key in ("gram", "sums", "approximate"):
            self.assertEqual(left[key], right[key])
        self.assertNotEqual(left["true"], right["true"])
        self.assertAlmostEqual(left["approximate"][0]/8., ndtr(-1.))

    def test_collision_also_at_actual_initial_coefficient(self):
        # Two groups of eight rows. Identical first pass, actual ridge solution crosses
        # the clipping threshold on just one distribution.
        out = []
        for points in ([-1., 1.]*4, [-2., 2.]+[0.]*6):
            x = h.augment(np.asarray(points+[1.]*8)[:, None])
            gram = x.T @ x
            means = np.stack((x[:8].sum(axis=0), x[8:].sum(axis=0))).T
            rhs = means @ np.array([1., -1.])
            b = np.linalg.solve(gram+np.eye(2), rhs)
            np.testing.assert_allclose(b, np.array([-136., 64.])/225)
            values = x @ b
            clipped = np.r_[np.maximum(1., values[:8]), np.minimum(-1., values[8:])]
            out.append((gram, means, x.T @ clipped))
        np.testing.assert_array_equal(out[0][0], out[1][0])
        np.testing.assert_array_equal(out[0][1], out[1][1])
        self.assertFalse(np.allclose(out[0][2], out[1][2]))

    def test_real_two_rounds_and_delta(self):
        x, y, owners = training(1000)
        pool = w.Pool(4)
        try:
            harness.launch(pool)
            pool.install(x, y, [np.flatnonzero(owners == j) for j in range(4)])
            with TemporaryDirectory() as root:
                paths = {}
                for arm in ("normal_rebuild", "normal_delta"):
                    models, summary = harness.train(pool, 47, arm, Path(root)/(arm+".db"))
                    paths[arm] = models
                    for entry in summary["stages"]:
                        self.assertEqual(entry["first"]["exchanges"]+entry["second"]["exchanges"], 2)
                for full, updated in zip(*paths.values(), strict=True):
                    for a, b in zip(full, updated, strict=True):
                        np.testing.assert_allclose(a, b, atol=1e-7)
        finally:
            self.assertFalse(any(pool.close()))
