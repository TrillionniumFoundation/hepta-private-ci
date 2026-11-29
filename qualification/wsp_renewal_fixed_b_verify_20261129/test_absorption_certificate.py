"""Exact terminal absorption with irrelevant unreachable changes and counterexamples."""
from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "wsp_renewal_exact_certificate_20261129"))
import exact_dag_certificate as exact
from absorption_certificate import certify_absorption


def graph(first_probability=0.5):
    return dict(schema="hepta-own-law-full-task-v1", public={"deadline": 6},
        states=[{"tick": 0}, {"tick": 1}, {"tick": 1}], order=[0, 1, 2], initial=0,
        masks=[[True, True, False, False, True, True],
               [True, False, False, False, True, True],
               [True, False, False, False, True, True]],
        terminal=[[0, 0, 0, 0, -1, 1]] * 3,
        edges=[[[[first_probability, 1, .125], [.5, 2, .125]], [], []],
               [[], [], []], [[], [], []]])


def check(g, old, new, node):
    work = {}
    answer = certify_absorption(g, old, new, node, exact, work, lambda: None)
    return answer, work


def fraction(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


class AbsorptionControls(unittest.TestCase):
    def test_terminal_improvement_with_fees(self):
        result, work = check(graph(), [1, 4, 5], [1, 5, 5], 1)
        self.assertEqual(fraction(result["absorption_effect"]), 1)
        self.assertEqual((work["independent_old_dp_completed"],
            work["checker_policy_DPs_completed"], work["independent_occupancy_completed"],
            work["checker_occupancy_completed"]), (1, 2, 2, 1))

    def test_unreachable_harm_is_not_mistaken_for_reached_harm(self):
        result, _ = check(graph(), [4, 5, 5], [5, 4, 5], 0)
        self.assertEqual(result["changed_old_positive_nodes"], [0])
        self.assertEqual(fraction(result["absorption_effect"]), 2)
        self.assertGreater(result["exact"]["negative_advantage_nodes"], 0)
        self.assertEqual(result["exact"]["reached_negative_advantage_nodes"], 0)

    def test_unchanged_reachable_policy_has_zero_effect(self):
        result, _ = check(graph(), [0, 5, 5], [0, 4, 4], None)
        self.assertEqual((result["changed_old_positive_nodes"],
                          fraction(result["absorption_effect"])), ([], 0))

    def test_new_continuation_is_not_an_absorbing_edit(self):
        with self.assertRaises(ValueError):
            check(graph(), [0, 5, 5], [1, 4, 5], 0)

    def test_second_reachable_change_is_refused(self):
        with self.assertRaises(ValueError):
            check(graph(), [1, 4, 4], [1, 5, 5], 1)

    def test_stored_dyadic_weights_are_not_normalized(self):
        p = .5 - 2**-54
        result, _ = check(graph(p), [1, 4, 5], [1, 5, 5], 1)
        self.assertEqual(fraction(result["absorption_effect"]), 2 * Fraction.from_float(p))
        self.assertEqual(fraction(result["exact"]["maximum_exact_outgoing_normalization_error"]),
                         Fraction(1, 2**54))


if __name__ == "__main__":
    unittest.main()
