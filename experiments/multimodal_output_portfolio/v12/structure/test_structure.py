"""Independent numerical and policy checks. No external data required."""

import unittest
from unittest.mock import patch

import numpy as np

import model
from followup import bound


class StructureTests(unittest.TestCase):
    def test_complex_completion_ignores_hidden_entries(self):
        rng = np.random.default_rng(43)
        u = rng.standard_normal((8, 4, 3)) + 1j*rng.standard_normal((8, 4, 3))
        v = rng.standard_normal((8, 4)) + 1j*rng.standard_normal((8, 4))
        truth = u[..., None] * v[:, None, None]
        seen = np.ones((4, 4), dtype=bool)
        seen[2, 1] = seen[3, 3] = False
        incomplete = np.where(seen[None, :, None, :], truth, np.nan)
        left, right = model.rank_one(incomplete, seen)
        np.testing.assert_allclose(left[..., None]*right[:, None, None], truth,
                                   atol=1e-12, rtol=1e-12)

    def test_disconnected_rows_rejected(self):
        seen = np.ones((4, 4), dtype=bool)
        seen[3] = False
        with self.assertRaises(ValueError):
            model.rank_one(np.ones((1, 4, 1, 4)), seen)

    def test_noise_weight_sum_and_evidence(self):
        r = np.random.default_rng(123).normal(size=(128, 8))
        slope, offset = model.fit_noise(r)
        scales = np.sqrt(-0.5 / slope)
        np.testing.assert_allclose((np.exp(offset) * scales**8).sum(), 1)
        value = model.evidence(r[:2], r[8:12], (slope, offset))
        dist = np.sum((r[:2, None] - r[8:12])**2, axis=-1)
        direct = np.log(np.exp(slope * dist[..., None] + offset).sum(-1))
        np.testing.assert_allclose(value, direct, atol=1e-11)

    def test_confident_stop_and_missing_channel(self):
        inputs = [np.array([[1], [0]]), np.ones((2, 1))]
        confident = np.zeros((1, 64))
        confident[0, 5] = 100
        with patch.object(model, 'evidence', return_value=confident) as spy:
            p, paid = model.predict(inputs, (None, [None]*2, [None]*2), ((0, 1), 0.99))
        self.assertEqual(spy.call_count, 2)
        for call in spy.call_args_list:
            np.testing.assert_array_equal(call.args[0], [[1]])
        np.testing.assert_array_equal(paid, [[True, False, False, False],
                                             [False, True, False, False]])
        np.testing.assert_array_equal(p.argmax(1), [5, 5])

    def test_derived_boundary(self):
        for eta in (1e-6, 1, 2, 6):
            for cost in (0, 0.005, 0.05, 0.5, 1):
                p = bound(eta, cost)
                np.testing.assert_allclose(1-p+p*np.exp(-eta),
                                           np.exp(-eta*(1-cost)), atol=1e-12)

    def test_sixteen_choices_minimize_enumerated_risk(self):
        rng = np.random.default_rng(345)
        ids = np.arange(64)
        data = [np.eye(8)[rng.integers(0, 8, (64, 4))].reshape(64, -1)]
        data += [rng.random((64, d)) for d in model.WIDTH[1:]]
        heads = [model.fit_head(y, ids, m) for m, y in enumerate(data)]
        centers = [model.render(h, ids, m) for m, h in enumerate(heads)]
        prob = rng.dirichlet(np.ones(64), size=9)
        hard, mean, selected, mask = model.output_portfolio(prob, (heads, centers, None))

        def risk(output):
            return (prob * np.exp(-2*model.utility(model.losses(output, centers)))).sum(1)

        actual = risk(selected)
        for i in range(16):
            option = [mean[m] if i & (1 << m) else hard[m] for m in range(4)]
            self.assertTrue(np.all(actual <= risk(option) + 1e-12))
        for m in range(4):
            np.testing.assert_array_equal(
                selected[m], np.where(mask[:, m, None], mean[m], hard[m]))


if __name__ == '__main__':
    unittest.main()
