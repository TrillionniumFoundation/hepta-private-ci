import unittest
from fractions import Fraction
import numpy as np
from dual_direction import certify, propose


class DualDirectionTests(unittest.TestCase):
    def test_independent_boundary_and_farkas_certificates(self):
        a = np.array([[1.0, 0.0]], dtype="<f8")
        lam = np.array([1.0], dtype="<f8")
        exact = certify(a, np.array([1.0]), lam, Fraction(1))
        self.assertFalse(exact["recorded_constraint_ball_excluded"])
        above = np.nextafter(np.float64(1), np.float64(2))
        self.assertTrue(certify(a, np.array([above]), lam, Fraction(1))[
            "recorded_constraint_ball_excluded"])
        impossible = certify(np.array([[0.0, 0.0]]), np.array([1.0]), lam, Fraction(1))
        self.assertTrue(impossible["ray_unbounded_above"])
        self.assertTrue(impossible["recorded_constraint_ball_excluded"])

    def test_new_direction_recovers_a_two_constraint_obstruction(self):
        # A ray on the first row alone cannot exclude a unit ball.  The two
        # constraints jointly require (1,1), whose squared norm is two.
        a = np.eye(2, dtype="<f8"); b = np.ones(2, dtype="<f8")
        self.assertFalse(certify(a, b, np.array([1.0, 0.0]), Fraction(1))[
            "recorded_constraint_ball_excluded"])
        proposal, record = propose(a, b)
        self.assertEqual(record["new_numerical_solves"], 1)
        self.assertTrue(certify(a, b, proposal, Fraction(1))[
            "recorded_constraint_ball_excluded"])

    def test_feasible_problem_never_excluded(self):
        a = np.eye(2, dtype="<f8"); b = np.array([0.25, 0.25])
        proposal, _ = propose(a, b)
        self.assertFalse(certify(a, b, proposal, Fraction(1))[
            "recorded_constraint_ball_excluded"])
        self.assertTrue(np.all(a @ np.array([0.25, 0.25]) >= b))

    def test_invalid_proof_premises_refused(self):
        a = np.eye(1, dtype="<f8"); b = np.array([1.0])
        with self.assertRaises(ValueError): certify(a, b, np.array([-1.0]), Fraction(1))
        with self.assertRaises(ValueError): certify(a, b, np.array([float("nan")]), Fraction(1))
        with self.assertRaises(ValueError): certify(a.astype("f4"), b, b, Fraction(1))
        with self.assertRaises(ValueError): certify(a, b, b, Fraction(-1))

    def test_solver_evaluation_budget_is_enforced_by_the_objective(self):
        with self.assertRaisesRegex(TimeoutError, "evaluation budget"):
            propose(np.eye(2, dtype="<f8"), np.ones(2, dtype="<f8"), max_evaluations=1)


if __name__ == "__main__":
    unittest.main()
