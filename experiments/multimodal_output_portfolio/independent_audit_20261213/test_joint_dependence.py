"""Permutation, matrix-game, and explicit-coupling oracles for joint laws."""

from itertools import permutations
import unittest

import numpy as np
from scipy.optimize import linprog

from joint_dependence import analyze_payoffs, continuation_tables, robust_mixed, run_examples


class JointDependenceTests(unittest.TestCase):
    def test_three_by_three_against_all_permutations_and_matrix_game(self):
        orders = list(permutations(range(3)))
        for seed in range(5):
            table = np.random.default_rng(61213 + seed).normal(size=(4, 3, 3))
            game = np.column_stack([table[:, np.arange(3), order].mean(axis=1)
                                    for order in orders])
            report = analyze_payoffs(table)
            np.testing.assert_allclose(report["lower_values"], game.min(axis=1), atol=1e-12)
            np.testing.assert_allclose(report["upper_values"], game.max(axis=1), atol=1e-12)
            # An independently formulated finite matrix game has six nature
            # actions; it has no transport potentials or coupling variables.
            oracle = linprog(
                [0, 0, 0, 0, -1], A_ub=np.c_[-game.T, np.ones(len(orders))],
                b_ub=np.zeros(len(orders)), A_eq=[[1, 1, 1, 1, 0]], b_eq=[1],
                bounds=[(0, None)] * 4 + [(None, None)], method="highs",
            )
            self.assertTrue(oracle.success)
            mixed = report["robust_mixed"]
            self.assertAlmostEqual(mixed["value"], -oracle.fun, places=10)
            self.assertLess(abs(mixed["duality_gap"]), 1e-9)
            self.assertLess(abs(mixed["saddle_gap"]), 1e-9)
            self.assertLess(mixed["primal_residual"], 1e-9)
            self.assertLess(mixed["dual_residual"], 1e-9)
            coupling = np.array(mixed["worst_coupling"])
            np.testing.assert_allclose(coupling.sum(0), np.full(3, 1 / 3), atol=1e-12)
            np.testing.assert_allclose(coupling.sum(1), np.full(3, 1 / 3), atol=1e-12)
            self.assertGreaterEqual(mixed["value"] + 1e-10, max(game.min(axis=1)))

    def test_independence_and_opposite_dependence_flip_first_action(self):
        example = run_examples()["action_flip"]
        self.assertEqual(example["selected_groups"],
                         {"independent": 2, "positive": 0, "negative": 1})
        for coupling in example["laws"].values():
            law = np.array(coupling)
            np.testing.assert_allclose(law.sum(0), np.full(3, 1 / 3))
            np.testing.assert_allclose(law.sum(1), np.full(3, 1 / 3))
        # Direct expectation under explicitly declared laws, not an LP oracle.
        np.testing.assert_allclose(example["values"]["independent"], [1, 1, 1.2])
        np.testing.assert_allclose(example["values"]["positive"], [3, 1, 1.2])
        np.testing.assert_allclose(example["values"]["negative"], [1, 3, 1.2])

    def test_mixing_improves_only_common_ex_ante_coupling_game(self):
        table = np.array([[[2., 0.], [0., 2.]], [[0., 2.], [2., 0.]]])
        result = analyze_payoffs(table)
        np.testing.assert_allclose(result["robust_mixed"]["weights"], [0.5, 0.5], atol=1e-12)
        self.assertAlmostEqual(result["robust_pure_value"], 0)
        self.assertAlmostEqual(result["robust_mixed"]["value"], 1)
        self.assertAlmostEqual(result["mixed_minus_pure"], 1)
        # Nature that can react separately to each realized action destroys
        # the mixing premium; its weighted per-action minima are both zero.
        reactive = np.dot(result["robust_mixed"]["weights"], result["lower_values"])
        self.assertAlmostEqual(reactive, 0)

    def test_pointwise_dominated_action_gets_no_weight(self):
        weak = np.array([[0., 1.], [2., -1.]])
        result = analyze_payoffs(np.stack([weak, weak + 0.7]))
        self.assertEqual(result["robust_pure_group"], 1)
        np.testing.assert_allclose(result["robust_mixed"]["weights"], [0, 1], atol=1e-12)
        self.assertAlmostEqual(result["mixed_minus_pure"], 0)

    def test_additive_fixed_paths_are_dependence_invariant(self):
        left, right = np.array([1., -2., 3.]), np.array([0.2, 2., -1.])
        expected = left.mean() + right.mean()
        report = analyze_payoffs((left[:, None] + right[None, :])[None, :, :])
        for key in ("independent_values", "lower_values", "upper_values"):
            self.assertAlmostEqual(report[key][0], expected)

    def test_legal_menu_maximum_never_resurrects_forbidden_path(self):
        paths = np.array([np.ones((3, 3)) * x for x in (1, 3, 100, 2)])
        labels, values = continuation_tables(paths, [10, 10, 20, 20],
                                             [True, True, False, True])
        np.testing.assert_array_equal(labels, [10, 20])
        np.testing.assert_array_equal(values, np.array([np.full((3, 3), 3), np.full((3, 3), 2)]))
        with self.assertRaises(ValueError):
            continuation_tables(paths, [10, 10, 20, 20], [False] * 4)
        with self.assertRaises(ValueError):
            continuation_tables(paths, [10, 10, 20, 20], [1, 1, 0, 1])

    def test_negative_payoffs_and_common_affine_transform(self):
        table = np.array([[[2., 0.], [0., 2.]], [[0., 2.], [2., 0.]]])
        result = robust_mixed(2 * table - 7)
        self.assertAlmostEqual(result["value"], -5)
        np.testing.assert_allclose(result["weights"], [0.5, 0.5], atol=1e-12)
        constant = robust_mixed(np.full((2, 3, 3), -2.0))
        self.assertAlmostEqual(constant["value"], -2)

    def test_invalid_payoff_does_not_create_a_certificate(self):
        for table in (np.zeros((2, 2, 3)), np.full((2, 2, 2), np.nan), np.zeros((0, 2, 2))):
            with self.assertRaises(ValueError):
                analyze_payoffs(table)


if __name__ == "__main__":
    unittest.main()
