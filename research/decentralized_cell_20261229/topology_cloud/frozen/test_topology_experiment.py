import itertools
import unittest

import numpy as np

import topology_experiment as study


class TopologyTests(unittest.TestCase):
    def test_inventory_limits_paths_and_preserves_unobserved_compositions(self):
        rng = np.random.default_rng(7001)
        env = study.world(rng)
        traces = study.sample(rng, env, 1024, study.OBSERVED, 'factor_cues')
        cells, edges, paths = study.discover(traces)
        self.assertEqual(len(cells), 8)
        self.assertEqual(set(edges), {(f'first:{a}', f'second:{b}') for a, b in study.OBSERVED})
        self.assertEqual(set(paths) - set(edges), {(f'first:{a}', f'second:{b}') for a, b in study.UNSEEN})
        subset = {key: value[traces['left'] != 2] for key, value in traces.items()}
        subcells, _, subpaths = study.discover(subset)
        self.assertNotIn('first:2', subcells)
        self.assertTrue(all(a != 'first:2' for a, _ in subpaths))

    def test_two_stage_execution_matches_independent_affine_composition(self):
        rng = np.random.default_rng(7002)
        a = rng.normal(size=(5, 4)) / 10
        b = rng.normal(size=(5, 2)) / 10
        cells = {'a': study.Cell('a', 'raw.v1', 'latent.v1', a),
                 'b': study.Cell('b', 'latent.v1', 'output.v1', b)}
        x = rng.uniform(-1, 1, (50, 4))
        expected = x @ (a[:4] @ b[:4]) + a[4] @ b[:4] + b[4]
        actual = study.execute(cells, [('a', 'b')], np.zeros(len(x), dtype=int), x)
        np.testing.assert_allclose(actual, np.clip(expected, -1, 1), rtol=0, atol=1e-15)
        np.testing.assert_allclose(study.dense_paths(cells, [('a', 'b')], x)[:, 0], actual,
                                   rtol=0, atol=1e-15)

    def test_target_bound_and_seen_unseen_disjointness(self):
        rng = np.random.default_rng(7003)
        env = study.world(rng)
        self.assertFalse(set(study.OBSERVED) & set(study.UNSEEN))
        self.assertEqual(set(study.OBSERVED) | set(study.UNSEEN), set(itertools.product(range(4), repeat=2)))
        data = study.sample(rng, env, 8192, study.OBSERVED + study.UNSEEN, 'opaque_pair_cues')
        self.assertLessEqual(float(np.abs(data['target']).max()), 0.82 + 1e-14)

    def test_dominating_complete_control_prevents_acceptance(self):
        n = 512
        target = np.zeros((n, 2))
        predictions = {name: np.ones((n, 2)) for name in study.CONTROLS}
        predictions['composed_sparse'] = np.full((n, 2), 0.2)
        predictions['pooled_head'] = target.copy()
        costs = {name: {'declared_cost': 0.001} for name in predictions}
        result = study.qualify(predictions, target, costs, 0.05)
        self.assertFalse(result['accepted'])
        self.assertLess(result['final_log_evidence']['pooled_head'], 0)
        predictions['pooled_head'] = np.ones((n, 2))
        success = study.qualify(predictions, target, costs, 0.05)
        self.assertTrue(success['accepted'])
        self.assertLess(success['first_all_crossing'], n)

    def test_complete_cost_can_reverse_quality_improvement(self):
        n = 512
        target = np.zeros((n, 2))
        predictions = {name: np.full((n, 2), 0.1) for name in study.CONTROLS}
        predictions['composed_sparse'] = target.copy()
        costs = {name: {'declared_cost': 0.001} for name in predictions}
        costs['composed_sparse']['declared_cost'] = 0.02
        result = study.qualify(predictions, target, costs, 0.05)
        self.assertFalse(result['accepted'])
        self.assertTrue(all(g < 0 for g in result['mean_normalized_gains'].values()))


if __name__ == '__main__':
    unittest.main()
