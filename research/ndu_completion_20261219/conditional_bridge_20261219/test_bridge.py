"""Independent enumeration and finite differences, using artificial strings."""
import itertools
import math
import unittest
import numpy as np
from bridge import Topology, generate, initial_logits, objective, partition
from bridge import path_statistics, probabilities, score_gradient


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.logits = np.random.default_rng(817).normal(size=(9, 2))
        self.prob = probabilities(self.logits)

    def paths(self, topology):
        choices = [('a', 'b') if c == '_' else (c,) for c in topology.mask]
        return [''.join(row) for row in itertools.product(*choices)]

    def test_partition_and_occupations_against_full_enumeration(self):
        topology, target = Topology('_a_', 'ab'), 'bab'
        for rho in (0., .7, 2., 9.):
            z, counts = 0., np.zeros_like(self.prob)
            for path in self.paths(topology):
                log_p, one_counts = path_statistics(self.prob, topology, path)
                accuracy = sum(a == b for a, b, m in zip(path, target, topology.mask)
                               if m == '_') / topology.holes
                weight = math.exp(log_p - rho * accuracy)
                z += weight
                counts += weight * one_counts
            got_z, got_counts, _ = partition(self.prob, topology, target, rho)
            self.assertAlmostEqual(got_z, math.log(z), places=12)
            np.testing.assert_allclose(got_counts, counts / z, atol=1e-12)

    def test_both_global_gradients_by_all_coordinate_finite_differences(self):
        topologies = [Topology('_a_', 'ab'), Topology('a__', 'ab')]
        targets = ['bab', 'abb']
        for loss in ('conditional_nll', 'ndu'):
            _, exact = objective(self.logits, topologies, targets, loss)
            numeric = np.zeros_like(self.logits)
            for row, col in np.ndindex(*self.logits.shape):
                upper, lower = self.logits.copy(), self.logits.copy()
                upper[row, col] += 1e-5
                lower[row, col] -= 1e-5
                numeric[row, col] = (objective(upper, topologies, targets, loss)[0]
                                     - objective(lower, topologies, targets, loss)[0]) / 2e-5
            np.testing.assert_allclose(exact, numeric, atol=2e-10, rtol=1e-6)

    def test_full_support_partition_and_gradient(self):
        z, counts, _ = partition(self.prob, Topology('____', 'ab'))
        self.assertAlmostEqual(z, 0., places=12)
        np.testing.assert_allclose(score_gradient(self.prob, counts), 0., atol=1e-14)

    def test_constant_conditional_reward_requires_zero_gradient(self):
        topology = Topology('ab', 'ab')
        base, counts, _ = partition(self.prob, topology)
        self.assertLess(base, 0.)
        self.assertGreater(np.linalg.norm(score_gradient(self.prob, counts)), .1)
        for kind in ('ndu', 'conditional_nll'):
            value, gradient = objective(self.logits, [topology], ['ab'], kind)
            self.assertAlmostEqual(value, 0., places=12)
            np.testing.assert_allclose(gradient, 0., atol=1e-14)

    def test_map_and_bridge_distribution(self):
        topology = Topology('_a_', 'ab')
        paths = self.paths(topology)
        mass = np.array([math.exp(path_statistics(self.prob, topology, p)[0]) for p in paths])
        expected = mass / mass.sum()
        self.assertEqual(generate(self.prob, topology, 'map', 0), paths[int(mass.argmax())])
        counts = dict.fromkeys(paths, 0)
        for seed in range(4000):
            counts[generate(self.prob, topology, 'bridge', seed)] += 1
        np.testing.assert_allclose([counts[p] / 4000 for p in paths], expected, atol=.025)

    def test_boundary_and_support(self):
        theta = initial_logits(['ababa', 'aab'], 'ab')
        for mode in ('local', 'bridge', 'map'):
            out = generate(probabilities(theta), Topology('a_b_', 'ab'), mode, 18)
            self.assertEqual(out[0], 'a')
            self.assertEqual(out[2], 'b')
        with self.assertRaises(ValueError):
            Topology('_a_', 'ab').target_tokens('bbb')
        with self.assertRaises(ValueError):
            Topology('_', ' ')


if __name__ == '__main__':
    unittest.main(verbosity=2)
