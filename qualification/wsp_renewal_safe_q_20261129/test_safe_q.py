"""Analytic Q-projection, path, and convex-dual controls; no model benchmark."""
from fractions import Fraction as F
import unittest
import numpy as np
from safe_q import (MARGIN, exact_dual, local_projection, margin, old_context,
                    path_nodes, solve_dual)


def budget():
    pass


class SafeQControls(unittest.TestCase):
    def test_joint_local_projection_uses_both_Q_rows(self):
        scores = np.array([0., 0., 2., 0., 0., 0.])
        delta = local_projection(scores, np.ones(6, bool), 1, {})
        expected = np.array([1 + MARGIN / 2, -1 - MARGIN / 2, 0])
        np.testing.assert_allclose(delta, expected, atol=1e-14, rtol=0)
        self.assertLess(np.linalg.norm(delta), 2 + MARGIN)

    def test_STOP_tie_is_possible_but_fixed_positive_rival_is_not(self):
        scores = np.array([0., .2, -.1, .3, 0., 0.])
        delta = local_projection(scores, np.ones(6, bool), 0, {})
        after = scores.copy(); after[1:4] += delta
        self.assertEqual(int(after.argmax()), 0)
        scores[4], scores[5] = -.2, .2
        self.assertIsNone(local_projection(scores, np.ones(6, bool), 0, {}))

    def test_parent_margin_keeps_positive_gap_and_low_index_tie(self):
        scores = np.array([0., 2e-10, 0., 0., 0., 0.])
        self.assertEqual(margin(scores, 1, 0), 1e-10)
        self.assertEqual(margin(scores, 0, 4), 0)
        self.assertEqual(margin(scores, 4, 0), MARGIN)

    def test_coupled_projection_has_known_minimum(self):
        matrix = np.array([[1., 0.], [1., 1.]])
        delta, multipliers, result = solve_dual(matrix, np.array([1., 3.]), {}, budget)
        np.testing.assert_allclose(delta, [1.5, 1.5], atol=1e-10, rtol=0)
        self.assertTrue(result["converged"])
        self.assertTrue(np.all(multipliers >= 0))

    def test_exact_dual_excludes_only_the_recorded_ball(self):
        matrix, rhs = np.array([[1.]]), np.array([2.])
        _, lam, _ = solve_dual(matrix, rhs, {}, budget)
        evidence = exact_dual(matrix, rhs, lam, np.array([2.]), {}, budget)
        self.assertEqual(evidence, dict(lower_bound=F(2),
            original_ball_objective_bound=F(1, 2), recorded_constraint_ball_excluded=True))

    def test_maximum_old_path_is_a_lower_bound_not_total_occupancy(self):
        masks = [[True, True, False, False, True, True] for _ in range(3)]
        masks.append([True, False, False, False, True, True])
        terminal = [[F(0) for _ in range(6)] for _ in range(4)]
        terminal[3][5] = F(1)
        edges = [[[(F(1, 2), 1, F(0)), (F(1, 2), 2, F(0))], [], []],
                 [[(F(1), 3, F(0))], [], []],
                 [[(F(1), 3, F(0))], [], []], [[], [], []]]
        checked = (4, [0, 1, 2, 3], 0, masks, terminal, edges, F(0), 4)
        result = old_context(checked, [1, 1, 1, 0], {}, budget)
        self.assertEqual((path_nodes(result, 3), result["path_weights"][3],
                          result["advantage"][3][5]), ([0, 1], F(1, 2), F(1)))


if __name__ == "__main__":
    unittest.main()
