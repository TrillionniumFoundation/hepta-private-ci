"""Independent convex-program oracles for the frozen-head margin solver.

The small oracle enumerates active subsets in 2-by-2 logit coordinates. The
SLSQP oracle instead keeps the original weight coordinates, explicit protection
equalities, and every vocabulary competitor. Neither consumes the production
solver's reduced constraint matrix or nullspace basis.
"""
import itertools
import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from scipy.optimize import LinearConstraint, minimize

from margin_qp import make_problem, solve_cross_equalities, solve_margin


def active_subset_oracle(hidden, logits, targets, writable, protection, metric,
                         margin):
    """Enumerate all 16 subsets for two prefixes and two writable tokens."""
    h, z, p = map(lambda a: np.asarray(a, dtype=float),
                  (hidden, logits, protection))
    y, tokens = np.asarray(targets), list(writable)
    if h.shape[0] != 2 or len(tokens) != 2 or z.shape[1] <= 2:
        raise ValueError("oracle requires two prefixes, two writable tokens, outside rivals")
    inverse_metric = np.diag(1.0 / np.asarray(metric))
    projected_inverse = inverse_metric.copy()
    if len(p):
        projected_inverse -= (inverse_metric @ p.T
                              @ np.linalg.pinv(p @ inverse_metric @ p.T)
                              @ p @ inverse_metric)
    kernel = h @ projected_inverse @ h.T
    if np.min(np.linalg.eigvalsh(kernel)) <= 1e-10:
        raise ValueError("oracle requires independent target coordinates")
    inverse_objective = np.kron(np.eye(2), kernel)
    objective = np.kron(np.eye(2), np.linalg.inv(kernel))
    outside = [token for token in range(z.shape[1]) if token not in tokens]
    constraints, lower = [], []
    for step in range(2):
        target = int(y[step])
        target_column = tokens.index(target)
        other_column = 1 - target_column
        outside_row = np.zeros(4)
        outside_row[target_column * 2 + step] = 1.0
        constraints.append(outside_row)
        lower.append(max(z[step, outside]) - z[step, target] + margin)
        pair_row = outside_row.copy()
        pair_row[other_column * 2 + step] = -1.0
        constraints.append(pair_row)
        lower.append(z[step, tokens[other_column]] - z[step, target] + margin)
    constraints, lower = np.asarray(constraints), np.asarray(lower)
    feasible = []
    for count in range(5):
        for active in itertools.combinations(range(4), count):
            if active:
                face = constraints[list(active)]
                face_kernel = face @ inverse_objective @ face.T
                if np.linalg.matrix_rank(face_kernel, tol=1e-10) != count:
                    continue
                dual = np.linalg.solve(face_kernel, lower[list(active)])
                if np.min(dual) < -1e-8:
                    continue
                flat = inverse_objective @ face.T @ dual
            else:
                flat = np.zeros(4)
            if np.min(constraints @ flat - lower) < -1e-8:
                continue
            energy = float(0.5 * flat @ objective @ flat)
            coordinates = flat.reshape(2, 2, order="F")
            update = (projected_inverse @ h.T
                      @ np.linalg.solve(kernel, coordinates))
            feasible.append((energy, update, active))
    if not feasible:
        raise AssertionError("independent full-rank oracle found no feasible point")
    return min(feasible, key=lambda entry: entry[0])


def original_coordinate_slsqp(hidden, logits, targets, writable, protection,
                              metric, margin):
    """Solve all-vocabulary inequalities in original d-by-k weight coordinates."""
    h, z, p = map(lambda a: np.asarray(a, dtype=float),
                  (hidden, logits, protection))
    d, k = h.shape[1], len(writable)
    lookup = {int(token): column for column, token in enumerate(writable)}
    rows, lower = [], []
    for step, target in enumerate(targets):
        for rival in range(z.shape[1]):
            if rival == target:
                continue
            row = np.zeros((d, k))
            row[:, lookup[int(target)]] = h[step]
            if rival in lookup:
                row[:, lookup[rival]] -= h[step]
            rows.append(row.reshape(-1, order="F"))
            lower.append(z[step, rival] - z[step, target] + margin)
    full = np.asarray(rows)
    weights = np.tile(metric, k)
    constraints = [LinearConstraint(full, np.asarray(lower), np.inf)]
    if len(p):
        preservation = np.kron(np.eye(k), p)
        constraints.append(LinearConstraint(preservation, 0.0, 0.0))
    result = minimize(lambda flat: 0.5 * np.dot(weights * flat, flat),
                      np.zeros(d * k), jac=lambda flat: weights * flat,
                      method="SLSQP", constraints=constraints,
                      options={"ftol": 1e-12, "maxiter": 3000})
    if not result.success:
        raise AssertionError(f"independent SLSQP failed: {result.message}")
    if np.min(full @ result.x - lower) < -1e-7:
        raise AssertionError("SLSQP returned an infeasible original-coordinate point")
    update = result.x.reshape(d, k, order="F")
    if np.max(np.abs(p @ update), initial=0.0) > 1e-8:
        raise AssertionError("SLSQP violated original protection equalities")
    return update, float(result.fun)


class MarginQPTests(unittest.TestCase):
    def solve_checked(self, *args, **kwargs):
        problem = make_problem(*args, **kwargs)
        update, diagnostics = solve_margin(problem)
        self.assertTrue(diagnostics["accepted"], diagnostics)
        self.assertGreaterEqual(diagnostics["minimum_margin"], problem.margin - 1e-7)
        self.assertLessEqual(diagnostics["protection_residual_max"], 1e-8)
        self.assertLessEqual(abs(diagnostics.get("gap", 0.0)),
                             1e-6 * max(1.0, diagnostics["energy"]))
        return problem, update, diagnostics

    def test_two_prefix_active_subset_oracle_with_diagonal_metric(self):
        for seed in range(6):
            with self.subTest(seed=seed):
                rng = np.random.default_rng(701 + seed)
                h, p = rng.normal(size=(2, 8)), rng.normal(size=(2, 8))
                z = rng.normal(size=(2, 7))
                y, writable = np.array([4, 1]), np.array([1, 4])
                metric = np.exp(rng.uniform(-1.0, 1.0, size=8))
                margin = 0.75
                expected_energy, expected_update, _ = active_subset_oracle(
                    h, z, y, writable, p, metric, margin)
                problem, actual, diagnostics = self.solve_checked(
                    h, z, y, writable, p, metric=metric, margin=margin)
                assert_allclose(actual, expected_update, atol=2e-7, rtol=2e-7)
                assert_allclose(diagnostics["energy"], expected_energy,
                                atol=1e-7, rtol=2e-7)
                old, old_diagnostics = solve_cross_equalities(problem)
                self.assertTrue(old_diagnostics["accepted"], old_diagnostics)
                self.assertIsNotNone(old)
                self.assertLessEqual(diagnostics["energy"],
                                     old_diagnostics["energy"] + 1e-7)

    def test_independent_original_coordinates_every_competitor(self):
        fixtures = [
            (911, [0, 3], [3, 0], 6, 7, 2),
            (912, [2, 2, 0, 2], [2, 0], 5, 7, 1),
            (913, [2, 1, 2], [2, 0, 1], 3, 6, 1),
        ]
        for seed, targets, writable, vocab, width, preserved in fixtures:
            with self.subTest(seed=seed):
                rng = np.random.default_rng(seed)
                h = rng.normal(size=(len(targets), width))
                p, z = rng.normal(size=(preserved, width)), rng.normal(
                    size=(len(targets), vocab))
                metric = np.linspace(0.5, 2.5, width)
                expected, expected_energy = original_coordinate_slsqp(
                    h, z, targets, writable, p, metric, 0.8)
                problem, actual, diag = self.solve_checked(
                    h, z, targets, writable, p, metric=metric, margin=0.8)
                assert_allclose(actual, expected, atol=3e-7, rtol=5e-7)
                assert_allclose(diag["energy"], expected_energy, atol=1e-7, rtol=5e-7)
                self.assertEqual(problem.constraint.shape[0],
                                 len(targets) * (len(writable) - (vocab == len(writable))))
                if vocab == len(writable):
                    self.assertFalse(any(label["outside_group"] for label in problem.labels))

    def test_strict_energy_gain_from_releasing_cross_prefix_equalities(self):
        h = np.eye(2)
        z = np.array([[0.0, 2.0, -10.0], [2.0, 0.0, -10.0]])
        problem, actual, diag = self.solve_checked(
            h, z, [0, 1], [0, 1], np.empty((0, 2)))
        old, previous = solve_cross_equalities(problem)
        self.assertTrue(previous["accepted"], previous)
        assert_allclose(actual, [[1.5, -1.5], [-1.5, 1.5]], atol=1e-8)
        assert_allclose(old, [[3.0, 0.0], [0.0, 3.0]], atol=1e-8)
        assert_allclose([diag["energy"], previous["energy"]], [4.5, 9.0], atol=1e-8)

    def test_rank_deficient_targets_allow_feasible_inequalities(self):
        h = np.array([[1.0, 0.0], [1.0, 0.0]])
        z = np.array([[0.0, 1.0, -3.0], [2.0, 0.0, -3.0]])
        problem, update, diag = self.solve_checked(
            h, z, [0, 0], [0, 1], np.empty((0, 2)))
        assert_allclose(update, [[1.0, -1.0], [0.0, 0.0]], atol=1e-8)
        assert_allclose(diag["margins"], [1.0, 4.0], atol=1e-8)
        desired = np.array([2.0, 1.0])
        self.assertGreater(np.linalg.matrix_rank(np.column_stack([h, desired])),
                           np.linalg.matrix_rank(h))
        old, old_diag = solve_cross_equalities(problem)
        self.assertIsNone(old)
        self.assertFalse(old_diag["accepted"])
        self.assertEqual(old_diag["status"], "rank_or_condition_rejected")

    def test_full_protection_feasible_zero_and_infeasible_deficit(self):
        for baseline, accepted in [(np.array([[3.0, 1.0, 0.0]]), True),
                                   (np.array([[0.0, 1.0, 0.0]]), False)]:
            with self.subTest(accepted=accepted):
                problem = make_problem([[1.0, 2.0]], baseline, [0], [0], np.eye(2))
                update, diag = solve_margin(problem)
                self.assertEqual(diag["accepted"], accepted)
                self.assertEqual(diag["status"], "no_free_parameters")
                self.assertEqual(diag["iterations"], 0)
                assert_array_equal(update, np.zeros((2, 1)))

    def test_conflicting_targets_are_infeasible_without_replacement(self):
        problem = make_problem([[1.0, 0.0], [1.0, 0.0]],
                               np.zeros((2, 3)), [0, 1], [0, 1], np.empty((0, 2)))
        update, diag = solve_margin(problem)
        self.assertIsNone(update)
        self.assertFalse(diag["accepted"])
        self.assertIn("infeasible", diag["status"])

    def test_full_50304_vocabulary_and_unsorted_writable_columns(self):
        h = np.array([[1.0, 0.3, 0.0, 0.4], [0.2, 1.0, 0.0, -0.1]])
        p = np.array([[0.0, 0.0, 1.0, 0.0]])
        z = np.full((2, 50304), -3.0)
        z[0, [285, 0, 50303]] = [2.0, 11.0, 8.0]
        z[1, [0, 285, 40000]] = [1.0, 10.0, 9.0]
        problem, update, diag = self.solve_checked(h, z, [285, 0], [285, 0], p,
                                                   margin=0.75)
        energy, expected, _ = active_subset_oracle(
            h, z, [285, 0], [285, 0], p, np.ones(4), 0.75)
        assert_allclose(update, expected, atol=1e-7, rtol=1e-7)
        assert_allclose(diag["energy"], energy, atol=1e-7, rtol=1e-7)
        candidate = z.copy()
        candidate[:, [285, 0]] += h @ update
        assert_array_equal(np.argmax(candidate, axis=1), [285, 0])
        for step, target in enumerate([285, 0]):
            rivals = np.delete(candidate[step], target)
            self.assertGreaterEqual(candidate[step, target] - np.max(rivals), 0.75 - 1e-7)
        self.assertEqual(problem.constraint.shape[0], 4)
        self.assertEqual([x["rival"] for x in problem.labels if x["outside_group"]],
                         [50303, 40000])

    def test_already_satisfied_boundary_has_zero_minimum_energy(self):
        h, z = np.eye(2), np.array([[4.0, 0.0, 1.0], [0.0, 4.0, 1.0]])
        _, update, diagnostics = self.solve_checked(
            h, z, [0, 1], [0, 1], np.zeros((3, 2)))
        assert_allclose(update, np.zeros((2, 2)), atol=1e-12)
        self.assertAlmostEqual(diagnostics["energy"], 0.0, places=12)

    def test_iteration_exhaustion_does_not_become_an_accepted_candidate(self):
        problem = make_problem(np.eye(2), [[0.0, 2.0, -10.0], [2.0, 0.0, -10.0]],
                               [0, 1], [0, 1], np.empty((0, 2)))
        update, diag = solve_margin(problem, max_iter=1)
        self.assertIsNone(update)
        self.assertFalse(diag["accepted"])
        self.assertIn("maximum iterations", diag["status"])

    def test_invalid_data_are_rejected_before_solving(self):
        base = {"hidden": np.eye(2), "logits": np.zeros((2, 3)), "targets": [0, 1],
                "writable": [0, 1], "protection": np.empty((0, 2))}
        changes = [{"writable": [0, 0]}, {"targets": [0, 2]}, {"metric": [1.0, 0.0]},
                   {"hidden": np.array([[np.nan, 0.0], [0.0, 1.0]])},
                   {"logits": np.full((2, 3), np.inf)},
                   {"hidden": np.eye(2, dtype=complex)}, {"targets": [0.0, 1.0]},
                   {"margin": 0.0}]
        for change in changes:
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    make_problem(**(base | change))


if __name__ == "__main__":
    unittest.main(verbosity=2)
