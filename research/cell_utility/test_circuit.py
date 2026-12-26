import unittest

import numpy as np

import circuit


class CircuitTests(unittest.TestCase):
    def test_non_iid_nested_disjoint_and_exact_aggregation(self):
        x, y = circuit.panel()
        prior = set()
        for n in circuit.USERS:
            shards = list(circuit.clients(y, 1, n, growing=True))
            rows = np.concatenate(shards)
            self.assertEqual(len(shards), n)
            self.assertTrue(all(len(np.unique(y[s])) == 1 for s in shards))
            self.assertEqual(len(set(rows)), n * 12)
            self.assertLess(rows.max(), 1100)
            self.assertLess(prior, set(rows))
            prior = set(rows)
            z = x[rows] / 16
            gram, rhs = circuit.aggregate(x, y, shards)
            np.testing.assert_array_equal(gram, z.T @ z)
            np.testing.assert_array_equal(rhs, z.T @ np.eye(10)[y[rows]])

    def test_ridge_objective_and_rewiring(self):
        x, y = circuit.panel()
        shards = list(circuit.clients(y, 12, 10, growing=True))
        ids = np.concatenate(shards)
        z, target = x[ids] / 16, np.eye(10)[y[ids]]
        heads, masks = circuit.models(*circuit.aggregate(x, y, shards), 12)
        losses = {k: ((z @ w - target) ** 2).sum(0) + (w ** 2).sum(0) for k, w in heads.items()}
        self.assertTrue(np.all(losses["dense"] <= losses["discovered"] + 1e-9))
        for key in masks:
            self.assertTrue(np.all(losses["discovered"] <= losses[key] + 1e-9))
        np.testing.assert_array_equal(np.sort(masks["discovered"].ravel()), np.sort(masks["rewired"].ravel()))

    def test_dispatch_exact_with_extreme_weights_and_ties(self):
        rng = np.random.default_rng(327)
        pixels = rng.integers(0, 17, size=(256, 64), dtype=np.int64)
        pixels[:2] = [[0], [16]]
        for limit in (0, 1, 8 << 24):
            weights = rng.integers(-limit, limit + 1, size=(65, 10), dtype=np.int64)
            weights[:, 3] = weights[:, 0]
            exact = (pixels @ weights[1:] + 16 * weights[0]).argmax(axis=1)
            for schedule in circuit.SCHEDULES:
                actual, cost = circuit.bounded_dispatch(pixels, weights, schedule)
                np.testing.assert_array_equal(exact, actual)
                self.assertLessEqual(cost["reads"], 16 * len(pixels))
                self.assertLessEqual(cost["edges"], 10 * cost["reads"])

    def test_common_features_cancel_in_pairwise_bounds(self):
        pixels = np.zeros((1, 64), dtype=np.int64)
        weights = np.ones((65, 10), dtype=np.int64)
        weights[0, 1] = 2
        prediction, cost = circuit.bounded_dispatch(pixels, weights, "pairwise")
        self.assertEqual((prediction.tolist(), cost), ([1], {"reads": 0, "edges": 0}))

    def test_outside_bounds_fails_closed(self):
        pixels = np.zeros((1, 64), dtype=np.int64)
        weights = np.zeros((65, 10), dtype=np.int64)
        for invalid in (-1, 17):
            pixels[0, 3] = invalid
            with self.assertRaises(ValueError):
                circuit.bounded_dispatch(pixels, weights, "adaptive")
        pixels[0, 3] = 0
        weights[0, 0] = (8 << 24) + 1
        with self.assertRaises(ValueError):
            circuit.bounded_dispatch(pixels, weights, "pairwise")

    def test_route_accepts_evaluation_features_without_labels(self):
        a = [0] * 3072
        b = a.copy()
        b[0] = 1 << 24
        fit = [{"features_q24": a, "success": [True, False]},
               {"features_q24": b, "success": [False, True]}]
        _, route = circuit.projected_routes(fit, [{"features_q24": b}, {"features_q24": a}], [0, 1])
        self.assertEqual(route.tolist(), [1, 0])


if __name__ == "__main__":
    unittest.main()
