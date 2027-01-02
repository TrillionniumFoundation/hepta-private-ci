"""Three objective, protection and rejection tests against an independent fit."""

import unittest

import numpy as np

from gaussian_decoupling_field import GaussianField, fit_readout
from gaussian_distributed_readout import make_readout_shard, merge_readout_shards


def field_example():
    return GaussianField([[-0.8, 0.1], [0.2, -0.7], [1.0, 0.6], [-0.1, 1.1], [0.7, -0.3]],
                         [1.0, 2.0, 0.7, 1.3, 0.5],
                         [[0.2, 0.7], [1.1, -0.3], [-0.5, 1.2], [0.4, -0.2], [0.9, 0.1]],
                         ell2=0.8, sigma=0.6, nu=0.7, horizon=1.2)


def paired_rows(n):
    x = np.random.default_rng(2071 + n).normal(size=(n, 2))
    y = np.column_stack((np.sin(x[:, 0]) + x[:, 1] / 3, np.cos(x[:, 1]) - x[:, 0] / 2))
    return x, y


class DistributedReadoutTests(unittest.TestCase):
    def test_uneven_weighted_shards_match_direct_objective(self):
        field = field_example()
        x, y = paired_rows(11)
        weights = np.array([0, 1, 0.1, 4, 2, 7, 0.7, 0, 3, 5, 0.2])
        ids = [f"row-{i:03d}" for i in range(len(x))]
        parts = ([2, 0, 1], [4, 3], [10, 5, 9, 6, 8, 7])
        shards = [make_readout_shard(field, x[p], y[p], [ids[i] for i in p], weights[p]) for p in parts]
        candidate, report = merge_readout_shards(field, shards[::-1], 0.07, ids)
        direct, reference = fit_readout(field, x, y, 0.07, sample_weights=weights)
        np.testing.assert_allclose(candidate.readout, direct.readout, rtol=2e-12, atol=2e-12)
        for key in ("weighted_data_half_mse", "regularized_objective", "readout_change_l2"):
            self.assertAlmostEqual(report[key], reference[key], places=12)
        self.assertLess(report["reduced_stationarity_l2"], 2e-12)
        self.assertAlmostEqual(report["total_weight"], float(weights.sum()), places=12)
        self.assertEqual((report["worker_qr_count"], report["merge_qr_count"], report["readout_svd_count"]), (3, 2, 1))
        self.assertEqual(report["payload_bytes"], sum(len(s.to_payload()) for s in shards))
        self.assertFalse(report["raw_data_authenticity_verified"])
        self.assertEqual(report["training_rows"], len(x))
        prior_error = y - field.features(0, x) @ field.readout
        self.assertAlmostEqual(report["parent_weighted_data_half_mse"],
                               float(np.sum(weights[:, None] * prior_error**2) / (2 * weights.sum())), places=12)
        repeated, _ = merge_readout_shards(field, shards, 0.07, ids[::-1])
        np.testing.assert_array_equal(repeated.readout, candidate.readout)

    def test_common_protection_matches_direct_and_zero_free_dimension(self):
        field = field_example()
        x, y = paired_rows(14)
        weights = np.linspace(0.2, 2.8, len(x))
        ids = list(range(len(x)))
        parts = (list(range(2)), list(range(2, 7)), list(range(7, 14)))
        shards = [make_readout_shard(field, x[p], y[p], p, weights[p]) for p in parts]
        anchors = np.array([[-0.4, 0.2], [0.8, -0.3]])
        candidate, report = merge_readout_shards(field, shards, 0.03, ids, anchors)
        direct, reference = fit_readout(field, x, y, 0.03, sample_weights=weights, protected_inputs=anchors)
        np.testing.assert_allclose(candidate.readout, direct.readout, rtol=2e-11, atol=2e-11)
        np.testing.assert_allclose(candidate.evaluate(0, anchors)["semantic_u"],
                                   field.evaluate(0, anchors)["semantic_u"], rtol=0, atol=2e-12)
        self.assertGreater(np.linalg.norm(candidate.readout - field.readout), 1e-5)
        self.assertEqual(report["protected_rank"], reference["protected_rank"])
        self.assertEqual(report["protection_rank_tolerance"], reference["protection_rank_tolerance"])
        self.assertEqual(report["protection_svd_count"], 1)
        self.assertAlmostEqual(report["regularized_objective"], reference["regularized_objective"], places=12)
        blocked, blocked_report = merge_readout_shards(field, shards, 0.03, ids, field.centers)
        np.testing.assert_array_equal(blocked.readout, field.readout)
        self.assertEqual(blocked_report["free_basis_dimension"], 0)
        self.assertEqual(blocked_report["readout_svd_count"], 0)

    def test_duplicate_omitted_mixed_parent_rejected_and_model_average_fails(self):
        field = field_example()
        x, y = paired_rows(6)
        ids = list(range(6))
        left = make_readout_shard(field, x[:3], y[:3], ids[:3])
        right = make_readout_shard(field, x[3:], y[3:], ids[3:])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            make_readout_shard(field, x[:2], y[:2], [0, 0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            merge_readout_shards(field, [left, right, left], 0.1, ids)
        with self.assertRaisesRegex(ValueError, "coverage"):
            merge_readout_shards(field, [left], 0.1, ids)
        changed = field.with_readout(field.readout + 0.01)
        mixed = make_readout_shard(changed, x[3:], y[3:], ids[3:])
        with self.assertRaisesRegex(ValueError, "parent"):
            merge_readout_shards(field, [left, mixed], 0.1, ids)
        with self.assertRaises(ValueError):
            make_readout_shard(field, x[:2], y[:2], [0, 1], [1, -1])
        with self.assertRaisesRegex(ValueError, "weight"):
            make_readout_shard(field, x[:2], y[:2], [0, 1], [1e308, 1e308])

        simple = GaussianField([[1.0], [-1.0]], [1, 1], [[0], [0]], 1, 1, 1, 1)
        query, target = np.array([[np.log(9)], [0]]), np.array([[1.0], [0]])
        pieces = [make_readout_shard(simple, query[i:i+1], target[i:i+1], [i]) for i in range(2)]
        global_fit, report = merge_readout_shards(simple, pieces, 1.0, [0, 1])
        local = [fit_readout(simple, query[i:i+1], target[i:i+1], 1.0)[0].readout for i in range(2)]
        average = (local[0] + local[1]) / 2
        np.testing.assert_allclose(global_fit.readout[:, 0], [5 / 17, 0], atol=2e-14)
        np.testing.assert_allclose(average[:, 0], [45 / 182, 5 / 182], atol=2e-14)
        phi = simple.features(0, query)
        gradient = phi.T @ (phi @ average - target) / 2 + average
        np.testing.assert_allclose(gradient[:, 0], [-61 / 910, 3 / 130], atol=2e-14)
        naive_objective = float(np.sum((phi @ average - target)**2) / 4 + np.sum(average**2) / 2)
        self.assertGreater(naive_objective, report["regularized_objective"])


if __name__ == "__main__":
    unittest.main()
