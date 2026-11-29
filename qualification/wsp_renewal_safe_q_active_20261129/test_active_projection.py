"""Independent KKT witnesses, deletion, degeneracy and abstention controls."""
import itertools
import json
import unittest
from unittest.mock import patch
import numpy as np
import active_projection as solver


def run(matrix, rhs):
    work = {}
    result = solver.solve_dual(np.array(matrix, float), np.array(rhs, float), work, lambda: None)
    return (*result, work)


def enumerate_projection(a, b):
    """Independent small-dimensional primal active-subset enumeration."""
    m, n = a.shape
    choices = []
    for size in range(n + 1):
        for indices in itertools.combinations(range(m), size):
            rows = a[list(indices)]
            if size:
                if np.linalg.matrix_rank(rows) != size:
                    continue
                values = np.linalg.solve(rows @ rows.T, b[list(indices)])
                point = rows.T @ values
                if min(values) < -1e-9:
                    continue
            else:
                point = np.zeros(n)
            if np.min(a @ point - b) >= -1e-9:
                choices.append((float(point @ point), point))
    return min(choices, key=lambda item: item[0])[1]


class ActiveProjectionTests(unittest.TestCase):
    def assert_kkt(self, a, b, expected):
        x, multipliers, report, work = run(a, b)
        a, b = np.array(a, float), np.array(b, float)
        self.assertTrue(report["converged"])
        np.testing.assert_allclose(x, expected, rtol=1e-8, atol=1e-9)
        np.testing.assert_allclose(x, a.T @ multipliers, rtol=0, atol=1e-10)
        self.assertTrue(np.all(multipliers >= 0))
        self.assertGreaterEqual(float(np.min(a @ x - b)), -1e-10)
        self.assertLess(abs(float(multipliers @ (a @ x - b))), 1e-8)
        return work

    def test_interior_and_independent_faces(self):
        self.assert_kkt([[1, 0], [0, 1]], [-1, -1], [0, 0])
        self.assert_kkt([[1, 0], [0, 1]], [1, 2], [1, 2])

    def test_oblique_face_and_duplicate_scaling(self):
        self.assert_kkt([[1, 1], [2, 2], [-1, 0]], [1, 2, -2], [.5, .5])

    def test_partial_step_keeps_pending_multiplier(self):
        work = self.assert_kkt([[0, 1], [1, .1], [-1, .1]], [1, .95, .95], [0, 9.5])
        self.assertGreater(work["active_row_deletions"], 0)
        self.assertGreater(work["exact_dependencies_proved"], 0)

    def test_finite_dyadic_kkt_witnesses(self):
        rng = np.random.default_rng(9173)
        for _ in range(12):
            basis = rng.integers(-4, 5, size=(2, 3)).astype(float)
            if np.linalg.matrix_rank(basis) < 2:
                continue
            point = basis.T @ np.array([.25, .5])
            extra = rng.integers(-3, 4, size=(4, 3)).astype(float)
            if np.any(np.sum(extra * extra, axis=1) == 0):
                continue
            a = np.vstack((basis, extra))
            b = np.r_[basis @ point, extra @ point - np.arange(1, 5)]
            self.assert_kkt(a, b, enumerate_projection(a, b))

    def test_inconsistent_dependent_rows_abstain_not_infeasibility(self):
        with self.assertRaises(solver.SolverAbstained):
            run([[1], [-1]], [1, 1])

    def test_exact_dependency_rejects_merely_near_dependence(self):
        work = {}
        with self.assertRaises(solver.SolverAbstained):
            solver.exact_dependency(np.array([[1., 0.]]), np.array([1., 1e-14]), work, lambda: None)

    def test_rational_cap_checks_initial_and_normalized_pivot(self):
        for cap in (2, 3):
            with patch.object(solver, "MAX_RATIONAL_BITS", cap):
                with self.assertRaisesRegex(solver.SolverAbstained, "rational bit cap"):
                    solver.exact_dependency(np.array([[.75, 0.]]),
                        np.array([3.5, 0.]), {}, lambda: None)

    def test_nonfinite_objective_refusal_keeps_json_safe_failure_evidence(self):
        work = {}
        with np.errstate(over="ignore", invalid="ignore"):
            with self.assertRaisesRegex(solver.SolverAbstained, "nonfinite objective"):
                solver.solve_dual(np.array([[1.]]), np.array([1e200]), work, lambda: None)
        json.dumps(work, allow_nan=False)
        self.assertEqual(work["global_constraint_scans"], 2)
        self.assertEqual(len(work["active_solver_trace"]), 1)

    def test_bad_inputs_and_bound(self):
        for a, b in [([[0]], [1]), ([[float("nan")]], [1]), ([[1]], [float("inf")])]:
            with self.assertRaises(ValueError):
                run(a, b)
        with patch.object(solver, "MAX_SCANS", 1):
            with self.assertRaises(solver.SolverAbstained):
                run([[1, 0], [0, 1]], [1, 2])

    def test_budget_interrupt_retains_attempted_work(self):
        work = {}
        def budget():
            if work.get("global_constraint_scans", 0):
                raise TimeoutError("control budget")
        with self.assertRaises(TimeoutError):
            solver.solve_dual(np.eye(2), np.ones(2), work, budget)
        self.assertEqual(work["global_constraint_scans"], 1)
        self.assertEqual(len(work["active_solver_trace"]), 1)


if __name__ == "__main__":
    unittest.main()
