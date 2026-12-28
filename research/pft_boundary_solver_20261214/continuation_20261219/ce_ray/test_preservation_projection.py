"""Independent dense-constraint checks for preservation metric projections."""

import itertools
import unittest

import numpy as np
from scipy.optimize import LinearConstraint, minimize

from preservation_projection import PreservationRows, _repair, metric_project


def full_vocabulary_constraints(parent_logits, classes, margin, features=None):
    """Expand every original winner-versus-competitor inequality directly."""
    parent = np.asarray(parent_logits, dtype=float)
    classes = np.asarray(classes, dtype=int)
    features = np.eye(len(parent)) if features is None else np.asarray(features, dtype=float)
    columns = {int(label): column for column, label in enumerate(classes)}
    a, b, pairs = [], [], []
    for row, logits in enumerate(parent):
        winner = int(np.argmax(logits))
        for competitor in range(len(logits)):
            if competitor == winner:
                continue
            coefficients = np.zeros(len(classes))
            if competitor in columns:
                coefficients[columns[competitor]] += 1.0
            if winner in columns:
                coefficients[columns[winner]] -= 1.0
            bound = float(logits[winner] - logits[competitor] - margin)
            if not np.any(coefficients):
                if bound < 0.0:
                    raise ValueError("fixed immutable competition is infeasible")
                continue
            a.append(np.kron(coefficients, features[row]))
            b.append(bound)
            pairs.append((row, competitor))
    width = features.shape[1] * len(classes)
    return np.asarray(a).reshape(-1, width), np.asarray(b), pairs


def full_vocabulary_multipliers(parent_logits, classes, slot_multipliers, pairs):
    """Place a compressed lower-bound multiplier on its largest immutable logit."""
    parent = np.asarray(parent_logits, dtype=float)
    columns = {int(label): column for column, label in enumerate(classes)}
    immutable = [label for label in range(parent.shape[1]) if label not in columns]
    result = []
    for row, competitor in pairs:
        winner = int(np.argmax(parent[row]))
        if competitor in columns:
            value = slot_multipliers[row, columns[competitor]]
        elif winner in columns and competitor == immutable[int(np.argmax(parent[row, immutable]))]:
            value = slot_multipliers[row, columns[winner]]
        else:
            value = 0.0
        result.append(value)
    return np.asarray(result)


def dense_projection_oracle(target, metric, a, b):
    """Enumerate independent active subsets and solve their dense KKT systems."""
    target = np.asarray(target, dtype=float)
    width = len(target)
    candidates = []
    for size in range(min(width, len(b)) + 1):
        for active in itertools.combinations(range(len(b)), size):
            if size:
                selected = a[list(active)]
                if np.linalg.matrix_rank(selected) < size:
                    continue
                kkt = np.block([[metric, selected.T],
                                [selected, np.zeros((size, size))]])
                solution = np.linalg.solve(
                    kkt, np.concatenate((metric @ target, b[list(active)])))
                point, multipliers = solution[:width], solution[width:]
            else:
                point, multipliers = target.copy(), np.empty(0)
            if np.any(a @ point > b + 2e-10) or np.any(multipliers < -2e-10):
                continue
            displacement = point - target
            objective = 0.5 * float(displacement @ metric @ displacement)
            candidates.append((objective, point))
    if not candidates:
        raise AssertionError("dense KKT oracle found no feasible candidate")
    return min(candidates, key=lambda candidate: candidate[0])


class PreservationRowTests(unittest.TestCase):
    def assert_row_projection(self, parent, classes, margin, values):
        parent, values = np.asarray(parent, dtype=float), np.asarray(values, dtype=float)
        rows = PreservationRows(parent, classes, margin=margin)
        projected = rows.project(values)
        self.assertTrue(rows.feasible(projected.values, tolerance=2e-12))
        self.assertTrue(np.all(projected.multipliers >= 0.0))
        self.assertTrue(np.all(projected.multipliers[~rows.active] == 0.0))
        self.assertTrue(np.all(rows.slacks(projected.values)[~rows.active] == 0.0))
        residuals = []
        for row in range(len(parent)):
            a, b, pairs = full_vocabulary_constraints(parent[row:row + 1], classes, margin)
            _, oracle = dense_projection_oracle(values[row], np.eye(len(classes)), a, b)
            np.testing.assert_allclose(projected.values[row], oracle, rtol=2e-11, atol=2e-11)
            multipliers = full_vocabulary_multipliers(
                parent[row:row + 1], classes, projected.multipliers[row:row + 1], pairs)
            residual = projected.values[row] - values[row] + a.T @ multipliers
            residuals.append(residual)
            self.assertAlmostEqual(float(multipliers @ (b - a @ projected.values[row])),
                                   0.0, delta=3e-10)
        residual_norm = float(np.linalg.norm(residuals))
        self.assertLess(residual_norm, 3e-10)
        self.assertAlmostEqual(projected.stationarity_residual_norm, residual_norm, delta=3e-11)
        return rows, projected

    def test_mixed_writable_and_immutable_winners(self):
        parent = [[4.0, 1.0, 2.0, -2.0], [0.0, 5.0, 1.0, 2.0], [0.0, 1.0, 4.0, 2.0]]
        for values in [[[5.0, -4.0], [7.0, 8.0], [-3.0, 5.0]],
                       [[-5.0, -10.0], [-2.0, 9.0], [-10.0, 0.0]]]:
            with self.subTest(values=values):
                rows, _ = self.assert_row_projection(parent, [2, 0], 0.4, values)
                np.testing.assert_array_equal(rows.winner_columns, [1, -1, 0])
                np.testing.assert_allclose(rows.bounds, [[1.6, 2.6], [3.6, 4.6], [1.6, 3.6]])
                np.testing.assert_allclose(rows.immutable_slacks, [2.6])

    def test_one_writable_class_lower_and_upper_bounds(self):
        rows, projected = self.assert_row_projection(
            [[3.0, 0.0], [0.0, 3.0]], [0], 0.5, [[-4.0], [4.0]])
        np.testing.assert_allclose(projected.values, [[-2.5], [2.5]])
        np.testing.assert_allclose(projected.multipliers, [[1.5], [1.5]])
        self.assertTrue(rows.feasible(projected.values))
        perturbed = projected.values.copy()
        perturbed[1, 0] = np.nextafter(2.5, np.inf)
        self.assertFalse(rows.feasible(perturbed))
        self.assertTrue(rows.feasible(perturbed, tolerance=1e-12))

    def test_all_writable_has_no_artificial_winner_lower_bound(self):
        parent, classes = [[3.0, 1.0, 2.0]], [2, 0, 1]
        values = np.array([[-8.0, -10.0, -7.0]])
        rows, projected = self.assert_row_projection(parent, classes, 0.25, values)
        self.assertFalse(rows.active[0, 1])
        self.assertLess(projected.values[0, 1], 0.0)
        translated = rows.project(values - 20.0)
        np.testing.assert_allclose(translated.values, projected.values - 20.0, atol=2e-12)
        np.testing.assert_allclose(translated.multipliers, projected.multipliers, atol=2e-12)

    def test_single_class_vocabulary_has_no_active_constraints(self):
        rows, projected = self.assert_row_projection([[3.0]], [0], 9.0, [[-17.0]])
        self.assertFalse(rows.active.any())
        np.testing.assert_array_equal(projected.values, [[-17.0]])
        np.testing.assert_array_equal(projected.multipliers, [[0.0]])
        huge = PreservationRows([[0.0]], [0], 1e308).project([[-1e308]])
        np.testing.assert_array_equal(huge.values, [[-1e308]])
        np.testing.assert_array_equal(huge.multipliers, [[0.0]])

    def test_large_prefix_average_avoids_overflow(self):
        rows = PreservationRows([[0.0, 0.0, 0.0]], [0, 1, 2])
        projected = rows.project([[8e307, 1.2e308, 1.4e308]])
        np.testing.assert_allclose(projected.values / 1e308,
                                   [[17.0 / 15, 17.0 / 15, 17.0 / 15]], atol=3e-15)
        np.testing.assert_allclose(projected.multipliers / 1e308,
                                   [[0.0, 1.0 / 15, 4.0 / 15]], atol=3e-15)
        self.assertLess(projected.stationarity_residual_norm / 1e308, 3e-15)

    def test_fixed_immutable_infeasibility_is_rejected(self):
        with self.assertRaises(ValueError):
            PreservationRows([[0.0, 3.0, 2.9]], [0], margin=0.2)

    def test_signed_adjoint_is_linear_and_inactive_slot_is_rejected(self):
        parent, classes = [[3.0, 1.0, 2.0]], [2, 0, 1]
        rows = PreservationRows(parent, classes, margin=0.25)
        first, second = np.array([[2.0, 0.0, -1.0]]), np.array([[-0.5, 0.0, 0.7]])
        a, _, pairs = full_vocabulary_constraints(parent, classes, 0.25)
        full = full_vocabulary_multipliers(parent, classes, first, pairs)
        np.testing.assert_allclose(rows.adjoint(first).ravel(), a.T @ full)
        np.testing.assert_allclose(rows.adjoint(first + second), rows.adjoint(first) + rows.adjoint(second))
        invalid = first.copy()
        invalid[0, 1] = 1.0
        with self.assertRaises(ValueError):
            rows.adjoint(invalid)


class MetricProjectionTests(unittest.TestCase):
    def assert_metric_diagnostics(self, result, target, q, features, rows,
                                  parent, classes, margin):
        target, q, features = (np.asarray(value, dtype=float)
                               for value in (target, q, features))
        a, b, pairs = full_vocabulary_constraints(parent, classes, margin, features)
        metric = np.kron(np.eye(len(classes)), q)
        target_vector = target.reshape(-1, order="F")
        point = result.point.reshape(-1, order="F")
        multipliers = full_vocabulary_multipliers(parent, classes, result.multipliers, pairs)
        self.assertTrue(rows.feasible(features @ result.point))
        self.assertTrue(np.all(a @ point <= b + 3e-11))
        self.assertTrue(np.all(result.multipliers >= 0.0))
        self.assertTrue(np.all(result.multipliers[~rows.active] == 0.0))
        np.testing.assert_allclose(result.slacks, rows.slacks(features @ result.point), atol=1e-13)
        np.testing.assert_allclose(
            (features.T @ rows.adjoint(result.multipliers)).reshape(-1, order="F"),
            a.T @ multipliers, atol=2e-12)
        displacement = point - target_vector
        primal = 0.5 * float(displacement @ metric @ displacement)
        dual_point = target_vector - np.linalg.solve(metric, a.T @ multipliers)
        dual_displacement = dual_point - target_vector
        dual = (0.5 * float(dual_displacement @ metric @ dual_displacement)
                + float(multipliers @ (a @ dual_point - b)))
        complementarity = float(multipliers @ (b - a @ point))
        np.testing.assert_allclose(
            [result.objective, result.gap_upper_diagnostic,
             result.gap.complementarity_term, result.gap.stationarity_term,
             result.gap.dual_lower_diagnostic],
            [primal, primal - dual, complementarity,
             primal - dual - complementarity, dual], rtol=2e-10, atol=3e-10)
        self.assertEqual(result.gap.constraint_count, int(rows.active.sum()))
        self.assertGreaterEqual(result.primal_residual_norm, 0.0)
        self.assertGreaterEqual(result.dual_residual_norm, 0.0)
        optimum_value, optimum = dense_projection_oracle(target_vector, metric, a, b)
        self.assertLessEqual(primal - optimum_value, result.gap_upper_diagnostic + 3e-10)
        return optimum_value, optimum, a, b, metric

    def test_nondiagonal_metric_matches_dense_kkt_and_slsqp(self):
        parent, classes, margin = [[4.0, 0.0, 2.0], [0.0, 5.0, 1.0]], [2, 0], 0.25
        q = np.array([[2.0, 0.6], [0.6, 1.2]])
        features = np.array([[1.0, 0.4], [-0.3, 1.2]])
        target = np.array([[5.0, -4.0], [2.0, 5.0]])
        rows = PreservationRows(parent, classes, margin)
        result = metric_project(target, q, features, rows, anchor=np.zeros_like(target),
                                max_iterations=2000, gap_tolerance=1e-10)
        self.assertTrue(result.numerical_converged)
        self.assertLessEqual(result.gap_upper_diagnostic, 1e-10)
        optimum_value, optimum, a, b, metric = self.assert_metric_diagnostics(
            result, target, q, features, rows, parent, classes, margin)
        target_vector = target.reshape(-1, order="F")
        independent = minimize(
            lambda point: 0.5 * float((point - target_vector) @ metric @ (point - target_vector)),
            np.zeros_like(target_vector), jac=lambda point: metric @ (point - target_vector),
            constraints=[LinearConstraint(a, -np.inf, b)], method="SLSQP",
            options={"ftol": 1e-12, "maxiter": 1000})
        self.assertTrue(independent.success, independent.message)
        np.testing.assert_allclose(independent.x, optimum, rtol=2e-7, atol=2e-7)
        self.assertAlmostEqual(independent.fun, optimum_value, delta=2e-9)
        np.testing.assert_allclose(result.point.reshape(-1, order="F"), optimum, atol=2e-5)

    def test_rank_deficient_features_match_dense_kkt(self):
        parent = [[3.0, 0.0, 1.0], [0.0, 3.0, 1.0], [0.0, 1.0, 3.0]]
        classes, margin = [0, 2], 0.2
        features = np.array([[1.0, 0.0], [2.0, 0.0], [-1.0, 0.0]])
        q = np.array([[2.0, 0.4], [0.4, 1.1]])
        target = np.array([[5.0, -4.0], [0.8, -0.3]])
        self.assertEqual(np.linalg.matrix_rank(features), 1)
        rows = PreservationRows(parent, classes, margin)
        result = metric_project(target, q, features, rows, anchor=np.zeros_like(target),
                                rho=0.7, max_iterations=4000, gap_tolerance=1e-10)
        self.assertTrue(result.numerical_converged)
        _, optimum, _, _, _ = self.assert_metric_diagnostics(
            result, target, q, features, rows, parent, classes, margin)
        np.testing.assert_allclose(result.point.reshape(-1, order="F"), optimum, atol=2e-5)

    def test_zero_iteration_returns_anchor_with_its_actual_gap(self):
        parent, classes = [[0.0, 2.0]], [0]
        rows = PreservationRows(parent, classes)
        target, q, features, anchor = (np.array(value, dtype=float)
                                      for value in ([[10.0]], [[1.0]], [[1.0]], [[0.0]]))
        result = metric_project(target, q, features, rows, anchor=anchor, max_iterations=0)
        self.assertEqual((result.status, result.iterations, result.numerical_converged),
                         ("iteration_limit", 0, False))
        np.testing.assert_array_equal(result.point, anchor)
        self.assert_metric_diagnostics(result, target, q, features, rows, parent, classes, 0.0)
        self.assertAlmostEqual(result.gap_upper_diagnostic, 50.0, delta=2e-12)

    def test_unconverged_gap_uses_safe_point_slacks_not_split_variable(self):
        parent, classes = [[0.0, 2.0]], [0]
        rows = PreservationRows(parent, classes)
        target, q, features, anchor = (np.array(value, dtype=float)
                                      for value in ([[10.0]], [[1.0]], [[1.0]], [[0.0]]))
        result = metric_project(target, q, features, rows, anchor=anchor,
                                max_iterations=1, gap_tolerance=0.0)
        self.assertEqual((result.status, result.iterations, result.numerical_converged),
                         ("iteration_limit", 1, False))
        self.assertGreater(result.shrink_factor, 0.0)
        self.assertLess(result.shrink_factor, 1.0)
        self.assert_metric_diagnostics(result, target, q, features, rows, parent, classes, 0.0)
        self.assertGreater(result.gap.complementarity_term, 1e-3)
        split_values = rows.project([[5.0]]).values
        wrong_complementarity = float(np.sum(result.multipliers * rows.slacks(split_values)))
        self.assertAlmostEqual(wrong_complementarity, 0.0, delta=1e-13)
        self.assertGreater(result.gap_upper_diagnostic
                           - result.gap.stationarity_term - wrong_complementarity, 1e-3)

    def test_infeasible_target_requires_strict_variable_anchor(self):
        rows = PreservationRows([[0.0, 2.0]], [0])
        for anchor, strict_margin in [(None, 0.0), ([[2.0]], 0.0), ([[0.0]], 2.0)]:
            with self.subTest(anchor=anchor, strict_margin=strict_margin):
                with self.assertRaises(ValueError):
                    metric_project([[10.0]], [[1.0]], [[1.0]], rows,
                                   anchor=anchor, strict_margin=strict_margin)

    def test_fixed_immutable_equality_does_not_invalidate_anchor(self):
        parent, classes = [[0.0, 2.0, 2.0]], [0]
        rows = PreservationRows(parent, classes)
        np.testing.assert_array_equal(rows.immutable_slacks, [0.0])
        result = metric_project([[4.0]], [[1.0]], [[1.0]], rows, anchor=[[0.0]],
                                max_iterations=1000, gap_tolerance=1e-10)
        self.assertTrue(result.numerical_converged)
        self.assert_metric_diagnostics(result, [[4.0]], [[1.0]], [[1.0]],
                                       rows, parent, classes, 0.0)

    def test_feasible_target_needs_no_anchor(self):
        rows = PreservationRows([[0.0, 2.0]], [0])
        result = metric_project([[0.5]], [[1.0]], [[1.0]], rows, max_iterations=0)
        self.assertEqual((result.status, result.iterations, result.numerical_converged),
                         ("target_feasible", 0, True))
        np.testing.assert_array_equal(result.point, [[0.5]])
        self.assertEqual(result.gap_upper_diagnostic, 0.0)

    def test_no_active_constraints_returns_target_in_any_spd_metric(self):
        rows = PreservationRows([[1.0]], [0], margin=9.0)
        target = np.array([[3.0], [-2.0]])
        q, features = np.array([[2.0, 0.4], [0.4, 1.0]]), np.array([[1.0, 2.0]])
        result = metric_project(target, q, features, rows, max_iterations=0)
        self.assertTrue(result.numerical_converged)
        self.assert_metric_diagnostics(result, target, q, features, rows, [[1.0]], [0], 9.0)
        np.testing.assert_array_equal(result.point, target)
        self.assertEqual(result.gap_upper_diagnostic, 0.0)

    def test_empty_protection_rows_return_target_without_anchor(self):
        parent, classes = np.empty((0, 3)), [2, 0]
        rows = PreservationRows(parent, classes)
        target = np.array([[3.0, -1.0], [-2.0, 4.0]])
        q, features = np.array([[2.0, 0.4], [0.4, 1.0]]), np.empty((0, 2))
        result = metric_project(target, q, features, rows, max_iterations=0)
        self.assertTrue(result.numerical_converged)
        self.assert_metric_diagnostics(result, target, q, features, rows, parent, classes, 0.0)
        np.testing.assert_array_equal(result.point, target)
        self.assertEqual(result.gap_upper_diagnostic, 0.0)

    def test_feasible_repair_approaches_boundary_without_fixed_retreat(self):
        rows = PreservationRows([[0.0, 2.0]], [0])
        anchor, features = np.zeros((1, 1)), np.ones((1, 1))
        anchor_slacks = rows.slacks(features @ anchor)
        fractions = []
        for excess in [0.5, 0.1, 1e-3, 1e-6, 1e-10]:
            candidate = np.array([[2.0 + excess]])
            safe, fraction = _repair(candidate, anchor, features, rows, anchor_slacks, 1.0)
            self.assertTrue(rows.feasible(features @ safe))
            self.assertGreater(fraction, 0.0)
            self.assertLess(fraction, 1.0)
            np.testing.assert_allclose(safe, (1.0 - fraction) * anchor + fraction * candidate)
            fractions.append(fraction)
        self.assertTrue(np.all(np.diff(fractions) > 0.0))
        self.assertGreater(fractions[-1], 1.0 - 1e-9)
        self.assertAlmostEqual(safe[0, 0], 2.0, delta=3e-10)


if __name__ == "__main__":
    unittest.main()
