"""Analytic algebra controls only; these are not neural capability benchmarks."""
from fractions import Fraction
import unittest
from exact_dag_certificate import certify


def fixture():
    return dict(schema="hepta-own-law-full-task-v1", public={"deadline": 6},
        states=[{"tick": 0}, {"tick": 1}], order=[0, 1], initial=0,
        masks=[[True, True, False, False, True, True],
               [True, False, False, False, True, True]],
        terminal=[[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, -1, 1]],
        edges=[[[[1, 1, 0.125]], [], []], [[], [], []]])


def delta(result):
    raw = result["initial_delta"]
    return Fraction(int(raw["numerator"]), int(raw["denominator"]))


class ExactCertificateControls(unittest.TestCase):
    def test_unchanged_actions(self):
        result = certify(fixture(), [0, 5], [0, 5])
        self.assertEqual((delta(result), result["all_graph_selected_advantages_nonnegative"],
                          result["all_state_values_nondecreasing"]), (0, True, True))

    def test_fee_and_positive_improvement(self):
        result = certify(fixture(), [0, 5], [1, 5])
        self.assertEqual((delta(result), result["initial_value_strictly_increases"],
                          result["positive_advantage_reached_nodes"]), (Fraction(7, 8), True, 1))

    def test_harm_after_entering_old_unvisited_state(self):
        result = certify(fixture(), [0, 5], [1, 4])
        self.assertEqual((delta(result), result["negative_advantage_nodes_first32"],
                          result["reached_negative_advantage_nodes"],
                          result["conditional_monotone_policy_theorem_applies"]),
                         (Fraction(-9, 8), [1], 1, False))

    def test_invalid_dag_is_not_certified(self):
        graph = fixture()
        graph["edges"][0][0][0][1] = 0
        with self.assertRaises(ValueError):
            certify(graph, [0, 5], [1, 5])


if __name__ == "__main__":
    unittest.main()
