"""Independent all-controls elimination and finite-noise-tree verification."""

import unittest

import numpy as np

from field_spd import NumericalRejection, riccati_design
from observed_riccati import observed_riccati


def condensed_optimum(fs, ds, cs, es, targets, hs, weights, initial):
    """Eliminate all states and solve once for all horizon actions at once."""
    n, r, m = ds.shape
    width = n * m
    hessian = np.diag(np.repeat(hs * weights, m))
    gradient = np.zeros(width)
    state, response = initial.copy(), np.zeros((r, width))
    for k in range(n + 1):
        cost_weight = hs[k] if k < n else 1.
        mapping, residual = es[k] @ response, es[k] @ state - targets[k]
        hessian += cost_weight * mapping.T @ mapping
        gradient += cost_weight * mapping.T @ residual
        if k < n:
            state = fs[k] @ state + cs[k]
            response = fs[k] @ response
            response[:, k*m:(k+1)*m] += ds[k]
    return -np.linalg.solve(hessian, gradient).reshape(n, m)


class ObservedControlTests(unittest.TestCase):
    def problem(self, seed=803):
        rng = np.random.default_rng(seed)
        n, r, m = 3, 4, 7
        fs = np.eye(r)[None] + .15 * rng.normal(size=(n, r, r))
        ds = .1 * rng.normal(size=(n, r, m))
        ds[:, 2:, :] = 0.  # action touches loss coordinates, not momentum directly
        cs = .1 * rng.normal(size=(n, r))
        es = np.repeat(np.c_[np.eye(2), np.zeros((2, 2))][None], n + 1, axis=0)
        targets = .3 * rng.normal(size=(n + 1, 2))
        hs, weights = np.array([.02, .04, .07]), np.array([.3, .8, 1.2])
        return rng, fs, ds, cs, es, targets, hs, weights

    def test_four_state_time_varying_target_against_condensed_horizon(self):
        for seed in (803, 809, 811):
            rng, fs, ds, cs, es, ts, hs, weights = self.problem(seed)
            for owner_count in (1, 2, 4):
                parts = [np.array_split(d, owner_count, axis=1) for d in ds]
                out = observed_riccati(fs, parts, np.zeros_like(fs), hs, weights, es, ts, cs)
                for initial in rng.normal(size=(4, 4)):
                    expected = condensed_optimum(fs, ds, cs, es, ts, hs, weights, initial)
                    state, actual, cost = initial.copy(), [], 0.
                    for k in range(len(fs)):
                        action = -out['K'][k] @ state + out['v'][k]
                        actual.append(action)
                        cost += hs[k] * (np.sum((es[k] @ state - ts[k]) ** 2)
                                         + weights[k] * (action @ action)) / 2
                        state = fs[k] @ state + cs[k] + ds[k] @ action
                    cost += np.sum((es[-1] @ state - ts[-1]) ** 2) / 2
                    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-11)
                    value = initial @ out['P'][0] @ initial / 2 + out['ell'][0] @ initial + out['constant'][0]
                    self.assertAlmostEqual(cost, value, places=11)

    def test_complete_finite_noise_tree_value(self):
        rng, fs, ds, cs, es, ts, hs, weights = self.problem()
        factors = np.array([np.diag([.02, .01, .03, .015]) for _ in fs])
        covariances = factors @ factors.transpose(0, 2, 1)
        out = observed_riccati(fs, [[d] for d in ds], covariances, hs, weights, es, ts, cs)
        initial = rng.normal(size=4)

        def visit(k, state):
            if k == len(fs):
                return np.sum((es[k] @ state - ts[k]) ** 2) / 2
            action = -out['K'][k] @ state + out['v'][k]
            stage = hs[k] * (np.sum((es[k] @ state - ts[k]) ** 2)
                             + weights[k] * (action @ action)) / 2
            mean = fs[k] @ state + cs[k] + ds[k] @ action
            # Eight equiprobable points have exactly zero mean and covariance Q.
            noises = np.concatenate([2 * factors[k].T, -2 * factors[k].T])
            return stage + sum(visit(k + 1, mean + noise) for noise in noises) / 8

        expected = visit(0, initial)
        value = initial @ out['P'][0] @ initial / 2 + out['ell'][0] @ initial + out['constant'][0]
        self.assertAlmostEqual(expected, value, places=11)

    def test_time_varying_rectangular_observations(self):
        rng, fs, ds, cs, es, ts, hs, weights = self.problem()
        es = rng.normal(size=es.shape)
        out = observed_riccati(fs, [[d] for d in ds], np.zeros_like(fs), hs, weights, es, ts, cs)
        initial = rng.normal(size=4)
        expected = condensed_optimum(fs, ds, cs, es, ts, hs, weights, initial)
        state = initial.copy()
        for k in range(len(fs)):
            action = -out['K'][k] @ state + out['v'][k]
            np.testing.assert_allclose(action, expected[k], rtol=1e-10, atol=1e-11)
            state = fs[k] @ state + cs[k] + ds[k] @ action

    def test_identity_observation_matches_immutable_original(self):
        rng, fs, ds, cs, _, _, _, _ = self.problem()
        target = rng.normal(size=4)
        cov = np.repeat((.001 * np.eye(4))[None], len(fs), axis=0)
        original = riccati_design(fs, [[d] for d in ds], cov, .05, .8, target, cs)
        general = observed_riccati(fs, [[d] for d in ds], cov, .05, .8,
                                  np.repeat(np.eye(4)[None], 4, axis=0),
                                  np.repeat(target[None], 4, axis=0), cs)
        for name in ('P', 'ell', 'constant', 'K', 'v'):
            np.testing.assert_allclose(general[name], original[name], rtol=1e-12, atol=1e-12)

    def test_zero_observation_and_action_map(self):
        _, fs, ds, cs, es, ts, hs, weights = self.problem()
        out = observed_riccati(fs, [[np.zeros_like(d)] for d in ds], np.zeros_like(fs),
                              hs, weights, np.zeros_like(es), ts, cs)
        np.testing.assert_array_equal(out['K'], 0)
        np.testing.assert_array_equal(out['v'], 0)
        expected = (np.sum(hs * np.sum(ts[:-1] ** 2, axis=1)) + np.sum(ts[-1] ** 2)) / 2
        self.assertAlmostEqual(out['constant'][0], expected, places=12)

    def test_invalid_shapes_costs_and_covariance_rejected(self):
        _, fs, ds, cs, es, ts, hs, weights = self.problem()
        args = [fs, [[d] for d in ds], np.zeros_like(fs), hs, weights, es, ts, cs]
        changes = [(3, 0.), (4, [-1., 1., 1.]), (5, es[:-1]), (6, ts[:, :1]),
                   (2, -np.repeat(np.eye(4)[None], 3, axis=0)),
                   (1, [[ds[0]], [ds[1][:, :2]], [ds[2]]])]
        for position, value in changes:
            trial = args.copy(); trial[position] = value
            with self.subTest(position=position), self.assertRaises(NumericalRejection):
                observed_riccati(*trial)

    def test_nonfinite_terminal_or_backward_value_rejected(self):
        with np.errstate(over='ignore', invalid='ignore'):
            for transition, observation, target in [(0., 1e308, 0.), (0., 1., 1e308), (1e155, 1., 0.)]:
                with self.assertRaises(NumericalRejection):
                    observed_riccati(np.array([[[transition]]]), [[np.zeros((1, 1))]],
                                     np.zeros((1, 1, 1)), 1., 1.,
                                     np.full((2, 1, 1), observation), np.full((2, 1), target))

    def test_complex_inputs_are_not_silently_projected_to_real(self):
        _, fs, ds, cs, es, ts, hs, weights = self.problem()
        args = [fs, [[d] for d in ds], np.zeros_like(fs), hs, weights, es, ts, cs]
        for position in (0, 2, 3, 4, 5, 6, 7):
            trial = args.copy()
            trial[position] = np.asarray(trial[position], dtype=np.complex128)
            trial[position].flat[0] += 1j
            with self.subTest(position=position), self.assertRaises(NumericalRejection):
                observed_riccati(*trial)
        trial = args.copy()
        trial[1] = [[d.astype(np.complex128) + 1j] for d in ds]
        with self.assertRaises(NumericalRejection):
            observed_riccati(*trial)

    def test_nonfinite_or_underflowed_effort_product_rejected(self):
        _, fs, ds, cs, es, ts, _, _ = self.problem()
        with np.errstate(over='ignore', under='ignore', invalid='ignore'):
            for step, weight in ((1e-300, 1e-300), (1e300, 1e300),
                                 (np.nan, 1.), (1., np.inf)):
                with self.subTest(step=step, weight=weight), self.assertRaises(NumericalRejection):
                    observed_riccati(fs, [[d] for d in ds], np.zeros_like(fs),
                                     step, weight, es, ts, cs)


if __name__ == '__main__':
    unittest.main(verbosity=2)
