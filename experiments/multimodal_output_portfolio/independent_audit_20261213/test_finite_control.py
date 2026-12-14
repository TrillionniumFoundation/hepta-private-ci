"""Independent finite-problem checks, not language-model quality tests."""
from dataclasses import replace
from fractions import Fraction
from itertools import permutations, product
import math
import unittest

from finite_control import (
    Bellman, Model, OBSERVE, STOP, State, best_committed, best_fixed_priority,
    certainty_equivalent, fixed_priority_policy, policy_ablation, policy_statistics,
)


class FiniteControlTests(unittest.TestCase):
    def test_terminal_boundary(self):
        model = Model()
        for q in product(range(3), repeat=4):
            state = State(q, Fraction(1, 2), 0)
            solver = Bellman(model)
            self.assertEqual(solver.choose(state), STOP)
            self.assertEqual(solver.value(state), model.terminal(q))

    def test_independent_deterministic_one_step_oracle(self):
        model = Model(probabilities=((Fraction(1),) * 4,) * 2, alignment_bonus=0.0)
        for costs in ((1, 1, 1, 1), (2, 1, 2, 2), (2, 2, 2, 2)):
            candidate = replace(model, costs=costs)
            state = State((0, 0, 0, 0), Fraction(1, 2), 1)
            expected = max([0.0] + [0.5 - candidate.cost_price * c for c in costs if c <= 1])
            self.assertAlmostEqual(Bellman(candidate).value(state), expected)

    def test_bayes_probabilities_and_budget(self):
        model = Model()
        initial = State((0, 1, 1, 0), Fraction(2, 5), 5)
        for action in model.actions(initial)[1:]:
            branches = model.branches(initial, action)
            self.assertAlmostEqual(sum(p for p, _ in branches), 1.0)
            self.assertAlmostEqual(sum(p * float(s.belief) for p, s in branches), float(initial.belief))
            for _, successor in branches:
                self.assertEqual(successor.budget, initial.budget - model.cost(action))
                self.assertLessEqual(sum(successor.quality) - sum(initial.quality), 1)

    def test_entropic_recursion_matches_joint_distribution(self):
        a = certainty_equivalent([(0.2, -2), (0.8, 1)], 0.4)
        b = certainty_equivalent([(0.7, 3), (0.3, 5)], 0.4)
        nested = certainty_equivalent([(0.3, a), (0.7, b)], 0.4)
        direct = -math.log(0.06 * math.exp(0.8) + 0.24 * math.exp(-0.4) + 0.49 * math.exp(-1.2) + 0.21 * math.exp(-2)) / 0.4
        self.assertAlmostEqual(nested, direct)

    def test_adaptive_dominates_prepaid_priority_and_greedy(self):
        for risk in (0.0, 0.4):
            model = Model(risk_aversion=risk)
            state = State((0, 0, 0, 0), Fraction(1, 2), 4)
            solver = Bellman(model)
            dynamic = policy_statistics(model, state, solver.choose)
            greedy = policy_statistics(model, state, solver.greedy)
            static = best_committed(model, state)
            priority = best_fixed_priority(model, state)
            self.assertAlmostEqual(dynamic["recursive_utility"], solver.value(state), places=11)
            self.assertGreaterEqual(dynamic["recursive_utility"] + 1e-10, greedy["recursive_utility"])
            self.assertGreaterEqual(dynamic["recursive_utility"] + 1e-10, static["recursive_utility"])
            self.assertGreaterEqual(dynamic["recursive_utility"] + 1e-10, priority["recursive_utility"])
            self.assertLessEqual(dynamic["mean_action_cost_units"], state.budget + 1e-10)

    def test_uninformative_observation_has_no_value(self):
        model = Model(observation_accuracy=Fraction(1, 2))
        state = State((0, 0, 0, 0), Fraction(1, 2), 4)
        solver = Bellman(model)
        self.assertNotEqual(solver.choose(state), OBSERVE)
        self.assertEqual({s.belief for _, s in model.branches(state, OBSERVE)}, {state.belief})

    def test_frozen_belief_forecast_matches_independent_fixed_mixture_oracle(self):
        model = Model()
        initial = State((0, 0, 0, 0), Fraction(2, 5), 3)
        frozen = replace(model, belief_update="frozen")
        probability_two_successes = 0.0
        for p1, s1 in frozen.branches(initial, 0):
            self.assertEqual(s1.belief, initial.belief)
            for p2, s2 in frozen.branches(s1, 0):
                self.assertEqual(s2.belief, initial.belief)
                if s2.quality[0] == 2:
                    probability_two_successes += p1 * p2
        mixture = ((1 - initial.belief) * model.probabilities[0][0]
                   + initial.belief * model.probabilities[1][0])
        expected = float(Fraction(2, 3) * mixture**2)
        self.assertAlmostEqual(probability_two_successes, expected)
        latent_regime_oracle = float(Fraction(2, 3) * (
            (1 - initial.belief) * model.probabilities[0][0]**2
            + initial.belief * model.probabilities[1][0]**2))
        self.assertGreater(latent_regime_oracle - probability_two_successes, 0.04)
        choose = policy_ablation(model, initial, "frozen_belief")
        self.assertEqual(choose(replace(initial, belief=Fraction(1, 10))),
                         choose(replace(initial, belief=Fraction(9, 10))))
        self.assertNotEqual(choose(initial), OBSERVE)

    def test_fixed_priority_against_hidden_regime_path_enumeration(self):
        model = Model(risk_aversion=0.4)
        initial = State((2, 1, 0, 0), Fraction(1, 3), 3)
        values = []
        for order in permutations(range(4)):
            leaves = []

            def enumerate_paths(regime, quality, budget, probability, cost):
                eligible = [m for m in order if quality[m] < 2 and model.costs[m] <= budget]
                if not eligible:
                    payoff = model.terminal(quality) - model.cost_price * cost
                    leaves.append((probability, payoff, cost))
                    return
                m = eligible[0]
                p = float(model.probabilities[regime][m] * Fraction(3 - quality[m], 3))
                for success, chance in ((1, p), (0, 1 - p)):
                    if chance == 0:
                        continue
                    successor = list(quality)
                    successor[m] += success
                    enumerate_paths(regime, tuple(successor), budget - model.costs[m],
                                    probability * chance, cost + model.costs[m])

            for regime, probability in ((0, 1 - initial.belief), (1, initial.belief)):
                enumerate_paths(regime, initial.quality, initial.budget, float(probability), 0)
            # Direct terminal distribution, without Bayesian transitions or recursive CE.
            expected = -math.log(math.fsum(
                p * math.exp(-model.risk_aversion * payoff) for p, payoff, _ in leaves
            )) / model.risk_aversion
            policy = fixed_priority_policy(model, order)
            actual = policy_statistics(model, initial, policy)
            self.assertAlmostEqual(actual["recursive_utility"], expected, places=12)
            self.assertAlmostEqual(actual["mean_action_cost_units"],
                                   math.fsum(p * c for p, _, c in leaves), places=12)
            self.assertEqual(policy(initial), policy(replace(initial, belief=Fraction(9, 10))))
            self.assertEqual(actual["observation_probability"], 0.0)
            values.append(expected)
        selected = best_fixed_priority(model, initial)
        self.assertAlmostEqual(selected["recursive_utility"], max(values), places=12)
        # Text is already saturated and must not incur an attempted-action charge.
        self.assertEqual(fixed_priority_policy(model, (0, 1, 2, 3))(initial), 1)


if __name__ == "__main__":
    unittest.main()
