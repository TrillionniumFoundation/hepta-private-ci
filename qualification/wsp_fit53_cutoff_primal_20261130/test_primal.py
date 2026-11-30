"""Four controls on manufactured dyadic systems; no original input reads."""
from fractions import Fraction
import unittest

import numpy as np

import primal


class PrimalControls(unittest.TestCase):
    def test_one_proposal_exact_rows_and_shared_ball(self):
        a = np.zeros((2, 147)); a[0, 0] = a[1, 1] = 1
        b, direction, work = np.array([1., 2.]), np.ones(2), {}
        x, _, _, report = primal.propose(a, b, direction, work, lambda: None)
        certificate = primal.certify(a, b, x, Fraction(6))
        self.assertTrue(certificate["recorded_relaxed_ball_has_exact_feasible_point"])
        self.assertEqual(work, dict(new_lstsq_calls_attempted=1, new_lstsq_calls_returned=1))
        self.assertEqual(report["active_rows"], [0, 1])
        self.assertFalse(certificate["represented_checkpoint_edit_created"])

    def test_inconsistent_active_equalities_do_not_prove_infeasibility(self):
        a = np.zeros((2, 147)); a[:, 0] = 1
        b = np.array([1., 2.])
        x, _, _, report = primal.propose(a, b, np.ones(2), {}, lambda: None)
        certificate = primal.certify(a, b, x, Fraction(10))
        self.assertEqual(report["rank"], 1)
        self.assertFalse(certificate["all_recorded_rows_satisfied"])
        self.assertTrue(certificate["failed_gate_is_not_an_infeasibility_certificate"])
        feasible = np.zeros(147); feasible[0] = 2
        self.assertTrue(primal.certify(a, b, feasible, Fraction(10))["recorded_relaxed_ball_has_exact_feasible_point"])

    def test_numerical_affine_success_outside_ball_refused(self):
        a = np.zeros((1, 147)); a[0, 0] = 1
        b = np.ones(1)
        x, _, _, _ = primal.propose(a, b, np.ones(1), {}, lambda: None)
        certificate = primal.certify(a, b, x, Fraction(1))
        self.assertTrue(certificate["all_recorded_rows_satisfied"])
        self.assertFalse(certificate["original_ball_satisfied"])
        self.assertFalse(certificate["recorded_relaxed_ball_has_exact_feasible_point"])

    def test_bad_inputs_and_expired_budget_refuse_before_lstsq(self):
        a = np.zeros((1, 147)); a[0, 0] = 1
        for direction in (np.zeros(1), -np.ones(1), np.array([np.nan])):
            work = {}
            with self.assertRaises(ValueError):
                primal.propose(a, np.ones(1), direction, work, lambda: None)
            self.assertNotIn("new_lstsq_calls_attempted", work)
        def expired():
            raise TimeoutError("manufactured deadline")
        work = {}
        with self.assertRaises(TimeoutError):
            primal.propose(a, np.ones(1), np.ones(1), work, expired)
        self.assertNotIn("new_lstsq_calls_attempted", work)


if __name__ == "__main__":
    unittest.main(verbosity=2)
