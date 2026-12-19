"""Independent limiting cases and reachable-policy tests for finite control."""

from fractions import Fraction
from itertools import product
import math
import unittest

from finite_control import Model, Solver, State, certainty_equivalent, joint_completion_counterexample


class FiniteControlTests(unittest.TestCase):
    def test_delayed_joint_completion_requires_planning(self):
        result = joint_completion_counterexample()
        self.assertAlmostEqual(result["optimal"], 0.8)
        self.assertEqual(result["greedy"], 0)

    def test_single_channel_matches_closed_form_geometric_completion(self):
        # No action has an information/portfolio advantage; success within n
        # trials is 1-(1-p)^n, an independent analytic answer.
        for p in (0.125, 0.5, 0.9):
            for n in range(1, 7):
                solver = Solver(Model((p,), (1,), unit_price=0, risk_aversion=0))
                self.assertAlmostEqual(solver.solve(State((0,), n + 1))[1], 1 - (1 - p) ** n)

    def test_entropic_value_matches_terminal_lottery_without_running_cost(self):
        model = Model((0.5,), (1,), unit_price=0, risk_aversion=0.8)
        value = Solver(model).solve(State((0,), 4))[1]
        self.assertAlmostEqual(value, -math.log(0.125 + 0.875 * math.exp(-0.8)) / 0.8)

    def test_complete_two_step_policy_enumeration(self):
        # Independently enumerate all deterministic depth-two decision trees.
        # The first outcome is observed before choosing either child action.
        p = (Fraction(1, 2), Fraction(3, 4))
        model = Model(tuple(map(float, p)), (1, 1), joint_weight=1,
                      unit_price=0, risk_aversion=0)
        initial = State((0, 0), 3)
        scores = [Fraction(0)]
        for first, child_success, child_failure in product(range(2), (-1, 0, 1), (-1, 0, 1)):
            total = Fraction(0)
            for hit, chance in ((1, p[first]), (0, 1 - p[first])):
                quality = [0, 0]
                quality[first] = hit
                second = child_success if hit else child_failure
                if second == -1 or quality[second] == 1:
                    payoff = Fraction(quality[0] * quality[1])
                else:
                    after = quality.copy()
                    after[second] = 1
                    payoff = p[second] * (after[0] * after[1])
                total += chance * payoff
            scores.append(total)
        self.assertAlmostEqual(Solver(model).solve(initial)[1], float(max(scores)))

    def test_all_reachable_histories_reserve_decode(self):
        model = Model((0.8, 0.6, 0.4, 0.9), (1, 2, 1, 3))
        solver = Solver(model)
        initial = State((0, 0, 0, 0), 8)
        pending, seen = [initial], set()
        while pending:
            state = pending.pop()
            if state in seen:
                continue
            seen.add(state)
            self.assertGreaterEqual(state.remaining, model.decode_cost)
            for action in model.legal(state)[1:]:
                pending.extend(s for probability, s in model.transitions(state, action) if probability)
        summary = solver.pathwise_summary(initial, lambda s: solver.solve(s)[0])
        self.assertLessEqual(summary["maximum_physical_cost"], initial.remaining)
        self.assertAlmostEqual(summary["probability_mass"], 1)
        self.assertGreater(len(seen), 100)

    def test_no_feasible_refinement_and_invalid_inputs(self):
        solver = Solver(Model((0.8,), (2,)))
        self.assertEqual(solver.solve(State((0,), 2)), (-1, 0.0))
        for budget in (0, -1, 33, 1.5):
            with self.assertRaises(ValueError):
                solver.solve(State((0,), budget))
        for probabilities in ((float("nan"),), (0,), (1.1,)):
            with self.assertRaises(ValueError):
                Model(probabilities, (1,))

    def test_recursive_operator_monotone_cash_invariant(self):
        values = ((0.2, -2), (0.3, 0.4), (0.5, 3))
        for risk in (0, 0.4, 10):
            value = certainty_equivalent(values, risk)
            shifted = certainty_equivalent([(p, v + 7) for p, v in values], risk)
            improved = certainty_equivalent([(p, v + (i == 1)) for i, (p, v) in enumerate(values)], risk)
            self.assertAlmostEqual(shifted, value + 7)
            self.assertGreaterEqual(improved, value)

    def test_near_zero_risk_limit(self):
        for risk in (1e-18, 1e-12, 1e-8):
            actual = certainty_equivalent(((0.5, 0.0), (0.5, 1.0)), risk)
            self.assertAlmostEqual(actual, 0.5 - risk / 8, places=12)

    def test_private_cache_statistics(self):
        first = Solver(Model((0.5,), (1,)))
        second = Solver(Model((0.5,), (1,)))
        first.solve(State((0,), 4))
        self.assertEqual(second.solve.cache_info().currsize, 0)


if __name__ == "__main__":
    unittest.main()
