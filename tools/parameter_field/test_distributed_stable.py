"""Compare distributed objectives and trust regions with original observations."""
import unittest
import numpy as np
from .distributed_stable import summarize_stable, merge_stable, solve_stable_summary
from .stable_transport import IllConditionedReadoutError, solve_stable_readout


class DistributedStableTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(319712)
        self.h = rng.normal(size=(57, 6))
        self.t = rng.normal(size=(57, 4)) + np.arange(57)[:, None]
        self.q = rng.uniform(0.01, 0.1, size=57)
        self.p = rng.normal(size=(4, 6))
        b = rng.normal(size=(6, 6))
        self.m = b @ b.T + np.eye(6)

    def leaf(self, indices, weights=None, contract='global-q-v1'):
        return summarize_stable(self.h[indices], self.t[indices],
                                 self.q[indices] if weights is None else weights, indices,
                                 coordinate_id='frozen-body-and-feature-schema', weight_contract_id=contract)

    def solve(self, summary, prior=None, **options):
        return solve_stable_summary(summary, self.p if prior is None else prior,
                                    expected_coordinate_id='frozen-body-and-feature-schema',
                                    expected_weight_contract_id='global-q-v1', **options)

    def test_shards_and_merge_topologies_match_original_metric_ball(self):
        shards = [self.leaf(i) for i in np.array_split(np.arange(57), [3, 17, 38])]
        balanced = merge_stable(merge_stable(shards[0], shards[1]), merge_stable(shards[2], shards[3]))
        chain = merge_stable(merge_stable(merge_stable(shards[0], shards[1]), shards[2]), shards[3])
        options = {'ridge': 0.05, 'radius': 0.4, 'feature_metric': self.m}
        direct = solve_stable_readout(self.h, self.t, self.p, row_weights=self.q, **options)
        for summary in [balanced, chain]:
            solved = self.solve(summary, **options)
            np.testing.assert_allclose(solved.field, direct.field, atol=1e-12, rtol=1e-12)
            for key in ['stored_regularized_objective', 'prior_weighted_half_squared_error',
                        'stored_weighted_half_squared_error', 'dual_objective_float64']:
                self.assertAlmostEqual(solved.diagnostics[key], direct.diagnostics[key], places=10)
            self.assertGreater(solved.diagnostics['irreducible_half_squared_error'], 1)
            self.assertNotIn('stored_centered_logit_max_error', solved.diagnostics)
            self.assertAlmostEqual(solved.diagnostics['row_weight_sum'], self.q.sum(), places=14)

    def test_absolute_target_summary_can_rebase_prior(self):
        summary = self.leaf(np.arange(57))
        prior = self.p + np.arange(6)
        actual = self.solve(summary, prior=prior, ridge=0.4)
        expected = solve_stable_readout(self.h, self.t, prior, ridge=0.4, row_weights=self.q)
        np.testing.assert_allclose(actual.field, expected.field, atol=1e-12, rtol=1e-12)

    def test_duplicate_identity_and_wrong_contract_are_rejected(self):
        a, b = self.leaf(np.arange(10)), self.leaf(np.arange(10, 57), contract='local-normalization')
        with self.assertRaisesRegex(ValueError, 'weight contract'):
            merge_stable(a, b)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            merge_stable(a, a)
        with self.assertRaisesRegex(ValueError, 'coordinate identity'):
            solve_stable_summary(a, self.p, expected_coordinate_id='changed-body',
                                 expected_weight_contract_id='global-q-v1', ridge=1)
        with self.assertRaisesRegex(ValueError, 'already embedded'):
            self.solve(a, ridge=1, row_weights=np.ones(6))

    def test_worker_local_normalization_changes_the_global_problem(self):
        first, second = np.arange(3), np.arange(3, 57)
        a = self.leaf(first, weights=np.full(3, 1/3))
        b = self.leaf(second, weights=np.full(54, 1/54))
        wrong = self.solve(merge_stable(a, b), ridge=0.1)
        intended = solve_stable_readout(self.h, self.t, self.p, ridge=0.1)
        self.assertGreater(np.linalg.norm(wrong.field - intended.field), 0.1)
        self.assertFalse(wrong.diagnostics['underlying_raw_observations_verified'])

    def test_undamped_guard_uses_original_observation_scale(self):
        h, target = np.zeros((100, 2)), np.zeros((100, 2))
        h[0, 0], h[1, 1], target[1] = 1, 1e-14, [1, -1]
        weights, prior = np.full(100, 0.01), np.zeros((2, 2))
        with self.assertRaises(IllConditionedReadoutError):
            solve_stable_readout(h, target, prior, row_weights=weights)
        summary = summarize_stable(h, target, weights, np.arange(100),
                                   coordinate_id='tiny-mode', weight_contract_id='mean100')
        with self.assertRaises(IllConditionedReadoutError):
            solve_stable_summary(summary, prior, expected_coordinate_id='tiny-mode',
                                  expected_weight_contract_id='mean100')
        bounded = solve_stable_summary(summary, prior, expected_coordinate_id='tiny-mode',
                                       expected_weight_contract_id='mean100', radius=0.25)
        self.assertLessEqual(np.linalg.norm(bounded.field), 0.25 + 1e-12)
