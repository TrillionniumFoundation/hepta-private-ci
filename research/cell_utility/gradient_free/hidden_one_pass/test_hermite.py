from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from ..hidden_clustering.test_protocol import training
from ..hidden_federated import wire as w
from ..hidden_two_pass import moments
from . import audit, harness, hermite as e, local


class OnePass(unittest.TestCase):
    def test_orthonormal_and_second_moment(self):
        for order, nodes in e.CONFIG.values():
            _, weights, transform = e.quadrature(order, nodes)
            np.testing.assert_allclose((transform/weights[:, None]).T @ transform,
                                       np.eye(order+1), atol=5e-12)
        rng = np.random.default_rng(91)
        means = rng.normal(size=(30, 97))
        means[:, -1] = 1.
        counts = np.arange(30)+8
        covariance = np.eye(97)
        covariance[-1, -1] = 0.
        directions = rng.normal(size=(97, 48))*.1
        directions[:, 0] = 0.
        labels = np.repeat(np.eye(10), 3, axis=0)
        for degree, nodes in e.CONFIG.values():
            gram, rhs, bound = e.moments_at((counts, means, covariance), directions, degree, nodes)
            alt, rhs2, limit, _ = audit.moments(directions, (labels, counts, means, covariance), degree, nodes)
            np.testing.assert_allclose(gram, alt, atol=1e-10)
            np.testing.assert_allclose(rhs, rhs2, atol=1e-10)
            self.assertGreaterEqual(np.linalg.eigvalsh(gram).min(), -1e-10)
            self.assertAlmostEqual(bound["analytic"], limit)
            self.assertTrue(np.all(gram[:, 0] == 0.))

    def test_gaussian_tail_and_analytic_limits(self):
        counts = np.full(30, 10)
        means = np.zeros((30, 97))
        means[:, -1] = 1.
        cov = np.zeros((97, 97))
        cov[0, 0] = 1.
        b = np.zeros((97, 48))
        b[0, :2] = (.5, -.5)
        fine = e.moments_at((counts, means, cov), b, 32, 128)[0]
        short, _, bounds = e.moments_at((counts, means, cov), b, 12, 128)
        self.assertAlmostEqual(fine[0, 0], fine[1, 1])
        self.assertAlmostEqual(fine[0, 0], -fine[0, 1], places=6)
        self.assertLess(np.linalg.norm(short-fine, ord=2), bounds["analytic"])
        self.assertGreater(bounds["remainder"], 0.)

    def test_actual_first_direction_non_gaussian_counterexample(self):
        values = []
        for pos in ([-1., 1.]*4, [-2., 2.]+[0.]*6):
            x = np.column_stack((np.asarray(pos+[1.]*8), np.ones(16)))
            sums = np.stack([x[:8].sum(axis=0), x[8:].sum(axis=0)]).T
            b = np.linalg.solve(x.T @ x+np.eye(2), sums @ np.array([1., -1.]))
            activation = np.tanh(x @ b)
            values.append((x.T @ x, sums, activation @ activation, activation[:8].sum()))
        for i in range(2):
            np.testing.assert_array_equal(values[0][i], values[1][i])
        for i in (2, 3):
            self.assertNotAlmostEqual(values[0][i], values[1][i])

    def test_reject_extra_round(self):
        x, y, _ = training(300)
        receiver = local.Client(1)
        msg = w.SHAPE.pack(len(x), len(x))+w.binary(x)+y.argmax(axis=1).astype(np.uint8).tobytes()
        receiver.process(w.INSTALL, 0, 0, msg)
        receipt = receiver.process(w.HELLO, local.INIT, 11, bytes([e.ARMS.index("hermite_delta")]))
        self.assertEqual(len(receipt), 36+(97*98//2+30*97)*8)
        with self.assertRaises(PermissionError):
            receiver.process(w.HELLO, local.HEAD, 11, bytes(4*w.ROWS*8))

    def test_real_workers_delta_and_one_pass(self):
        x, y, owners = training(1020)
        pool = w.Pool(4)
        try:
            harness.launch(pool)
            pool.install(x, y, [np.flatnonzero(owners == j) for j in range(4)])
            models = []
            with TemporaryDirectory() as root:
                for arm in ("hermite_delta", "hermite_rebuild"):
                    params, meta = harness.train(pool, 11, arm, Path(root)/(arm+".db"))
                    self.assertTrue(all(r["traffic"]["exchanges"] == 1 for r in meta["stages"]))
                    models.append(params)
                for fresh, updated in zip(*models, strict=True):
                    for u, v in zip(fresh, updated, strict=True):
                        np.testing.assert_allclose(u, v, atol=1e-7)
        finally:
            self.assertFalse(any(pool.close()))
