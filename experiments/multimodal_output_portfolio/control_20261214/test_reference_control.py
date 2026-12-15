"""Independent analytical counterexamples and complete-policy oracle checks."""

from fractions import Fraction
import math
import unittest

from reference_control import (
    Leaf,
    Policy,
    certainty_equivalent,
    enumerate_policies,
    fixtures,
    kl_divergence,
    kl_optimum,
    model_error_bound,
    optimize,
    perturbed_pair,
    policy_leaves,
)


class ReferenceControlTests(unittest.TestCase):
    def test_two_step_complementarity_beats_myopic_stop(self):
        model = fixtures()["two_step_complementarity"]
        result = optimize(model)
        myopic = optimize(model, steps=1)
        self.assertAlmostEqual(result[0], 0.8)
        self.assertEqual(result[1].action, 0)
        self.assertEqual(result[1].children[0].action, 0)
        self.assertAlmostEqual(myopic[0], 0.2)
        self.assertIsNone(myopic[1].action)
        self.assertEqual({leaf.cost for leaf in result[2]}, {3})

    def test_rare_branch_forbidden_despite_affordable_expected_cost(self):
        model = fixtures()["rare_unaffordable_branch"]
        expected_cost = Fraction(999, 1000) * 2 + Fraction(1, 1000) * 4
        self.assertLess(expected_cost, model.budget)
        self.assertEqual(expected_cost, Fraction(1001, 500))
        policies = enumerate_policies(model, state=0, steps=1, budget=3)
        self.assertEqual(len(policies), 1)
        self.assertIsNone(policies[0].action)
        self.assertAlmostEqual(optimize(model)[0], 0.1)

    def test_equal_modality_marginals_do_not_determine_joint_utility(self):
        positive_dependence = ((1, 1), (0, 0))
        exclusive = ((1, 0), (0, 1))
        for joint in (positive_dependence, exclusive):
            self.assertEqual([sum(row[i] for row in joint) / 2 for i in range(2)], [0.5, 0.5])
        joint_utilities = [sum(x * y for x, y in joint) / 2
                           for joint in (positive_dependence, exclusive)]
        self.assertEqual(joint_utilities, [0.5, 0.0])
        result = optimize(fixtures()["joint_dependence"])
        self.assertAlmostEqual(result[0], joint_utilities[0])
        self.assertEqual(result[1].action, 0)

    def test_time_shares_are_not_merton_exposure_weights(self):
        shares = (Fraction(1, 4), Fraction(3, 4))
        sigmas = (1, 2)
        sequential = sum(a * s * s for a, s in zip(shares, sigmas, strict=True))
        independent = sum(a * a * s * s for a, s in zip(shares, sigmas, strict=True))
        common = sum(a * s for a, s in zip(shares, sigmas, strict=True)) ** 2
        self.assertEqual(sequential, Fraction(13, 4))
        self.assertEqual(independent, Fraction(37, 16))
        self.assertEqual(common, Fraction(49, 16))
        self.assertNotEqual(sequential, independent)
        self.assertNotEqual(sequential, common)

    def test_state_dependent_selection_breaks_common_stationary_distribution(self):
        q1 = ((-1, 1), (1, -1))
        q2 = ((-2, 2), (2, -2))
        stationary = (Fraction(1, 2), Fraction(1, 2))

        def multiply(law, matrix):
            return tuple(sum(law[i] * matrix[i][j] for i in range(2)) for j in range(2))

        self.assertEqual(multiply(stationary, q1), (0, 0))
        self.assertEqual(multiply(stationary, q2), (0, 0))
        selected = (q1[0], q2[1])
        self.assertEqual(multiply(stationary, selected), (Fraction(1, 2), Fraction(-1, 2)))
        self.assertEqual(multiply((Fraction(2, 3), Fraction(1, 3)), selected), (0, 0))

    def test_policy_kl_variational_identity_and_zero_prior_support(self):
        rewards, prior, temperature = (0.1, 0.7, -0.4), (0.6, 0.3, 0.1), 0.3
        optimum, optimal_value = kl_optimum(rewards, prior, temperature)

        def objective(policy):
            return sum(p * r for p, r in zip(policy, rewards, strict=True)) - (
                temperature * kl_divergence(policy, prior)
            )

        self.assertAlmostEqual(objective(optimum), optimal_value, places=13)
        for i in range(21):
            for j in range(21 - i):
                policy = (i / 20, j / 20, (20 - i - j) / 20)
                gap = optimal_value - objective(policy)
                self.assertGreaterEqual(gap, -1e-13)
                self.assertAlmostEqual(gap, temperature * kl_divergence(policy, optimum), places=12)
        constrained, _ = kl_optimum((0, 1000), (1, 0), temperature)
        self.assertEqual(constrained, (1, 0))
        self.assertTrue(math.isinf(kl_divergence((0, 1), (1, 0))))

    def test_entropic_ce_translation_extremes_and_expectation_limit(self):
        leaves = (Leaf(Fraction(9, 10), 0.7, 1), Leaf(Fraction(1, 10), -0.6, 1))
        expected = certainty_equivalent(leaves)
        ce = certainty_equivalent(leaves, 2)
        translated = tuple(Leaf(leaf.probability, leaf.utility + 0.25, leaf.cost) for leaf in leaves)
        self.assertGreaterEqual(ce, -0.6)
        self.assertLessEqual(ce, expected)
        self.assertAlmostEqual(certainty_equivalent(translated, 2), ce + 0.25, places=13)
        self.assertAlmostEqual(certainty_equivalent(leaves, 1e-9), expected, places=8)
        self.assertAlmostEqual(certainty_equivalent(leaves, 1000), -0.6 - math.log(0.1) / 1000,
                               places=13)
        rare = optimize(fixtures()["entropic_tiny_probability"])
        self.assertAlmostEqual(rare[0], -0.6 + 300 * math.log(10) / 1000, places=13)
        self.assertEqual(rare[1].action, 0)

    def test_full_law_entropic_optimum_has_contingent_branch_decisions(self):
        model = fixtures()["contingent_entropic_policy"]
        value, policy, leaves = optimize(model)
        self.assertAlmostEqual(value, 0.75, places=13)
        self.assertEqual(policy.action, 0)
        self.assertEqual(policy.children[0].action, 0)
        self.assertIsNone(policy.children[1].action)
        self.assertEqual({leaf.cost for leaf in leaves}, {2, 3})
        self.assertTrue(all(leaf.cost <= model.budget for leaf in leaves))

    def test_finite_model_error_bound_under_common_feasible_policy_class(self):
        for seed in range(128):
            truth, approximation = perturbed_pair(seed)
            optimal_truth = optimize(truth)
            optimal_approximation = optimize(approximation)
            bound = model_error_bound(truth, approximation)
            realized_value = certainty_equivalent(
                policy_leaves(truth, optimal_approximation[1], state=0, budget=truth.budget)
            )
            self.assertLessEqual(abs(optimal_truth[0] - optimal_approximation[0]),
                                 bound["value_error_bound"] + 1e-12)
            self.assertGreaterEqual(optimal_truth[0] - realized_value, -1e-12)
            self.assertLessEqual(optimal_truth[0] - realized_value,
                                 bound["policy_gap_bound"] + 1e-12)

    def test_hidden_state_aliasing_creates_irreducible_control_gap(self):
        rewards_by_hidden_state = ((1, 0), (0, 1))
        aliased_value = max(sum(row[action] for row in rewards_by_hidden_state) / 2
                            for action in range(2))
        full_state_value = sum(max(row) for row in rewards_by_hidden_state) / 2
        self.assertEqual(aliased_value, 0.5)
        self.assertEqual(full_state_value, 1)

    def test_negative_emit_is_not_replaced_by_zero_or_fake_abstention(self):
        model = fixtures()["negative_emit"]
        result = optimize(model)
        self.assertAlmostEqual(result[0], -0.7)
        self.assertIsNone(result[1].action)
        self.assertIsNone(optimize(model, budget=0))

    def test_anytime_reserve_is_stronger_than_eventual_terminal_affordability(self):
        model = fixtures()["anytime_reserve_excludes_expensive_intermediate"]
        # Two refinements and final cheap emission cost exactly three, but the
        # intermediate state's immediate emission costs four with only two left.
        self.assertEqual(1 + 1 + 1, model.budget)
        eventual_only_policy = Policy(0, (Policy(0, (Policy(None),)),))
        with self.assertRaisesRegex(ValueError, "immediate emission reserve violated"):
            policy_leaves(model, eventual_only_policy, state=0, budget=model.budget)
        self.assertIsNone(optimize(model)[1].action)
        self.assertAlmostEqual(optimize(model)[0], 0.1)
        self.assertIsNone(optimize(model, state=1, steps=1, budget=2))


if __name__ == "__main__":
    unittest.main()
