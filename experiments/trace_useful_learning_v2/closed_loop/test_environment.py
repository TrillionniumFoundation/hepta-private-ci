"""Independent combinatorial checks of the closed-loop simulator."""
from fractions import Fraction
import unittest
from unittest.mock import patch

import run


class EnvironmentTests(unittest.TestCase):
    def test_known_trajectory_and_stall(self):
        state = (0, False)
        for action, expected in [(0, (0, True)), (0, (0, True)), (1, (1, False))]:
            state = run.advance((0,), *state, action)
            self.assertEqual(state, expected)
        self.assertEqual(run.episode(run.zero_policy(), (0,)), (0, 24, 3840))
        self.assertEqual(run.episode(None, (0,)), (16, 16, 256))

    def test_enumeration_matches_order_statistic_formula(self):
        metrics, _ = run.evaluate(run.zero_policy())
        # For k>0, a policy that always chooses 0 stalls at the first required
        # action-1 position. Its expected zero-based minimum is (16-k)/(k+1).
        expected = Fraction(1, 15)
        for k in (1, 2, 3):
            expected += 1 - Fraction(9, 160) * Fraction(16 - k, k + 1)
        self.assertEqual(metrics["risk"], expected / 4)
        self.assertEqual(metrics["success"], Fraction(1, 4))

    def test_recovery_policy_has_known_cost_and_same_teacher_probe(self):
        q = run.Q24
        policy = run.Policy(((q, 0),) * 4 + ((0, q), (0, 0)), 1)
        metrics, _ = run.evaluate(policy)
        self.assertEqual(metrics["risk"], Fraction(7, 96))
        self.assertEqual(metrics["success"], 1)
        self.assertEqual(metrics["actions"], Fraction(35, 2))
        self.assertEqual(run.teacher_probe(policy), run.teacher_probe(run.zero_policy()))
        self.assertEqual(run.teacher_probe(policy)["decimal"], 3 / 32)

    def test_collection_budget_and_frozen_behavior(self):
        policy = run.zero_policy()
        before = policy.identity()
        with patch.object(run, "teacher_query", wraps=run.teacher_query) as query:
            rows, cost = run.collect(17, "test", 1, policy, label_budget=31)
            self.assertEqual(query.call_count, 31)
        with patch.object(run, "teacher_query", wraps=run.teacher_query) as query:
            run.collect(17, "test-expert", 1, None, label_budget=31)
            self.assertEqual(query.call_count, 31)
        self.assertEqual(len(rows), 31)
        self.assertEqual(cost["teacher_queries"], 31)
        self.assertEqual(cost["environment_actions"], 31)
        self.assertTrue(all(row["action"] == 0 for row in rows))
        self.assertEqual(policy.identity(), before)


if __name__ == "__main__":
    unittest.main()
