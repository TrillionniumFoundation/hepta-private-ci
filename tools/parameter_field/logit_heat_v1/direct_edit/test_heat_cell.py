"""Independent finite-constraint checks, distinct from the digits experiment."""
import itertools
import unittest
import numpy as np
from heat_cell import gaussian, denominator, margin_projection, solve_edit


class CellChecks(unittest.TestCase):
    def test_projection_against_all_active_constraint_sets(self):
        rng = np.random.default_rng(9017)
        for case in range(24):
            original = rng.normal(size=4)
            target, margin = case % 4, 0.25 + case / 20
            projected = margin_projection(original, target, margin)
            rivals = [j for j in range(4) if j != target]
            candidates = []
            for count in range(4):
                for active in itertools.combinations(rivals, count):
                    if active:
                        rows = np.array([np.eye(4)[target] - np.eye(4)[j] for j in active])
                        candidate = original + rows.T @ np.linalg.solve(rows @ rows.T, np.full(count, margin) - rows @ original)
                    else:
                        candidate = original.copy()
                    if np.min(candidate[target] - candidate[rivals]) >= margin - 1e-12:
                        candidates.append(candidate)
            optimum = min(candidates, key=lambda value: np.sum((value - original) ** 2))
            np.testing.assert_allclose(projected, optimum, atol=2e-14, rtol=2e-14)
            self.assertLess(abs(np.sum(projected - original)), 3e-14)

    def test_schur_against_full_interpolation_system(self):
        rng = np.random.default_rng(317)
        base, protected, edits, query = [rng.normal(size=(n, 3)) for n in (4, 6, 3, 19)]
        changes = rng.normal(size=(3, 4)); changes -= changes.mean(axis=1, keepdims=True)
        cell = solve_edit(base, protected, edits, changes, width=0.7)
        centers = np.concatenate([protected, edits])
        targets = np.concatenate([np.zeros((6, 4)), denominator(edits, base, 0.7)[:, None] * changes])
        direct = np.linalg.solve(gaussian(centers, centers, 0.7), targets)
        expected = gaussian(query, centers, 0.7) @ direct / denominator(query, base, 0.7)[:, None]
        np.testing.assert_allclose(cell.evaluate(query), expected, atol=1e-12, rtol=1e-12)
        np.testing.assert_allclose(cell.evaluate(protected), 0, atol=2e-12)
        np.testing.assert_allclose(cell.evaluate(edits), changes, atol=2e-12)

    def test_sequential_conditional_cells_equal_joint_solution(self):
        rng = np.random.default_rng(433)
        base, protected, edits, query = [rng.normal(size=(n, 2)) for n in (3, 4, 4, 31)]
        changes = rng.normal(size=(4, 3)); changes -= changes.mean(axis=1, keepdims=True)
        first = solve_edit(base, protected, edits[:2], changes[:2], width=0.5)
        second = solve_edit(base, np.concatenate([protected, edits[:2]]), edits[2:], changes[2:] - first.evaluate(edits[2:]), width=0.5)
        joint = solve_edit(base, protected, edits, changes, width=0.5)
        np.testing.assert_allclose(first.evaluate(query) + second.evaluate(query), joint.evaluate(query), rtol=1e-11, atol=1e-11)

    def test_independent_edits_do_not_generally_add(self):
        base = np.array([[-1.0], [1.0]])
        protected, edits = np.array([[0.0]]), np.array([[-0.5], [0.5]])
        changes = np.array([[1.0, -1.0], [-1.0, 1.0]])
        first = solve_edit(base, protected, edits[:1], changes[:1])
        second = solve_edit(base, protected, edits[1:], changes[1:])
        residual = first.evaluate(edits) + second.evaluate(edits) - changes
        self.assertGreater(np.max(np.abs(residual)), 0.1)

    def test_collision_and_unstable_geometry_refused(self):
        base = np.array([[0.0], [1.0]])
        with self.assertRaises(ValueError):
            solve_edit(base, np.array([[0.0]]), np.array([[0.0]]), np.array([[1.0, -1.0]]))
        with self.assertRaises(ValueError):
            solve_edit(base, np.array([[0.0], [1e-9]]), np.array([[0.5]]), np.array([[1.0, -1.0]]))

    def test_empty_protection_and_bad_api(self):
        base = np.array([[0.0], [1.0]])
        cell = solve_edit(base, np.empty((0, 1)), np.array([[0.5]]), np.array([[1.0, -1.0]]))
        np.testing.assert_allclose(cell.evaluate(np.array([[0.5]])), [[1.0, -1.0]], atol=1e-14)
        for label, margin in [(True, 1), (2, 1), (0, 0), (0, np.nan)]:
            with self.assertRaises(ValueError):
                margin_projection(np.array([0.0, 1.0]), label, margin)


if __name__ == "__main__":
    unittest.main(verbosity=2)
