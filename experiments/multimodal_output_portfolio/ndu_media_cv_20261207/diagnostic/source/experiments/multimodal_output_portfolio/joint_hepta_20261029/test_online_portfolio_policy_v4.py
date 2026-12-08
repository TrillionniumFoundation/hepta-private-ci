"""Closed numeric decisions and mutable/hidden policy state rejection."""

import unittest
from unittest.mock import patch

import numpy as np

from .online_portfolio_policy_v4 import OnlinePortfolioPolicyV4
from .portfolio_ridge_v4 import PortfolioRidgeV4
from .sampled_branch_study_v3 import static_schedules


def head(outputs, chosen=0):
    intercept = np.ones(outputs, dtype=np.float64); intercept[chosen] = .1
    return PortfolioRidgeV4(np.zeros(3), np.ones(3), np.zeros((3, outputs)), intercept, 4, outputs)


class ClosedPolicyTests(unittest.TestCase):
    def test_Q41_returns_a_complete_canonical_schedule_from_only_one_public_vector(self):
        policy = OnlinePortfolioPolicyV4("initial_public_q41", "a" * 64, "b" * 64, head(41, 8))
        before = np.random.get_state()
        answer = policy.query(np.zeros((1, 3)))
        self.assertEqual(answer["schedule"], static_schedules()[8])
        self.assertEqual(answer["choice"], 8)
        after = np.random.get_state()
        self.assertEqual(before[0], after[0]); np.testing.assert_array_equal(before[1], after[1]); self.assertEqual(before[2:], after[2:])
        with self.assertRaises(TypeError):
            policy.query(np.zeros((1, 3)), future=np.ones(2))

    def test_static_and_STOP0_do_not_accept_hidden_predictors_or_queries(self):
        for arm, schedule in (("stop0", None), ("global_fixed", ("image", "stop"))):
            policy = OnlinePortfolioPolicyV4(arm, "a" * 64, "b" * 64, fixed_schedule=schedule)
            with self.assertRaises(ValueError):
                policy.query(np.zeros((1, 3)))
            with self.assertRaises(ValueError):
                OnlinePortfolioPolicyV4(arm, "a" * 64, "b" * 64, head(5), schedule)
        with self.assertRaises(ValueError):
            OnlinePortfolioPolicyV4("initial_public_q41", "a" * 64, "b" * 64, head(5))

    def test_mutated_arrays_method_substitution_and_unregistered_policy_type_fail_closed(self):
        numeric = head(5); policy = OnlinePortfolioPolicyV4("paid_prefix_innovation_q5", "a" * 64, "b" * 64, numeric)
        numeric.weights.setflags(write=True); numeric.weights[0, 0] = 10.; numeric.weights.setflags(write=False)
        with self.assertRaises(ValueError):
            policy.snapshot()
        fresh = OnlinePortfolioPolicyV4("paid_prefix_input_history_q5", "a" * 64, "b" * 64, head(5))
        with patch.object(PortfolioRidgeV4, "predict", lambda self, x: np.zeros((1, 5))):
            with self.assertRaises(ValueError):
                fresh.query(np.zeros((1, 3)))
        class Unregistered(OnlinePortfolioPolicyV4):
            pass
        custom = Unregistered("stop0", "a" * 64, "b" * 64)
        with self.assertRaises(ValueError):
            custom.snapshot()
        fixed = OnlinePortfolioPolicyV4("global_fixed", "a" * 64, "b" * 64, fixed_schedule=("stop",))
        object.__setattr__(fixed, "fixed_schedule", ("shared", "shared", "stop"))
        with self.assertRaises(ValueError):
            fixed.snapshot()


if __name__ == "__main__":
    unittest.main()
