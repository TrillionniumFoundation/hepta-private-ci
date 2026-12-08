"""Counterexamples and sharp bounds for changing versions, with exact arithmetic."""

from fractions import Fraction
import unittest

from stability import check_gain, matvec
from switching import check_switching_family, experiment, tracking_envelope


class SwitchingTests(unittest.TestCase):
    def test_individual_certificates_do_not_imply_a_common_one(self):
        a = (("1/2", 2), (0, "1/2"))
        b = (("1/2", 0), (2, "1/2"))
        self.assertTrue(check_gain(a, (8, 1), "3/4")["passed"])
        self.assertTrue(check_gain(b, (1, 8), "3/4")["passed"])
        self.assertFalse(check_switching_family((a, b), (8, 1), "3/4")["passed"])
        self.assertFalse(check_switching_family((a, b), (1, 8), "3/4")["passed"])
        self.assertEqual(matvec(b, matvec(a, (1, 1))),
                         (Fraction(5, 4), Fraction(21, 4)))

    def test_switching_and_drift_counterexamples_are_exact(self):
        result = experiment()
        self.assertTrue(result["negative_switching"]["observed_growth_bound_holds"])
        self.assertTrue(result["common_norm_tracking"]["certificate"]["passed"])
        self.assertTrue(result["common_norm_tracking"]["all_bounds_hold"])
        self.assertTrue(result["sharp_scalar_tracking"]["all_bounds_equal"])

    def test_time_varying_envelope_matches_expanded_recurrence(self):
        result = tracking_envelope(2, ("1/2", "1/3", 0), ("1/4", 0, "1/7"))
        self.assertEqual(result, (Fraction(2), Fraction(5, 4), Fraction(5, 12), Fraction(1, 7)))

    def test_individual_gains_below_one_can_leave_a_nonzero_error(self):
        result = experiment()["nonuniform_contraction"]
        self.assertTrue(result["final_equals_closed_form"])
        self.assertEqual(result["closed_form_final"], "65/129")
        self.assertTrue(all(0 <= Fraction(row["gain"]) < 1 for row in result["trajectory"]))
        self.assertGreater(Fraction(result["trajectory"][-1]["state"]), Fraction(1, 2))

    def test_frozen_map_has_geometric_bound(self):
        bounds = tracking_envelope(3, ["3/4"] * 5, [0] * 5)
        self.assertEqual(bounds, tuple(3 * Fraction(3, 4) ** n for n in range(6)))

    def test_invalid_inputs_do_not_create_certificates(self):
        for args in [(0, (1,), (0,)), (-1, (), ()), (0, (), (0,)), (0, (0,), (-1,))]:
            with self.assertRaises(ValueError):
                tracking_envelope(*args)
        with self.assertRaises(TypeError):
            tracking_envelope(0.0, (), ())
        with self.assertRaises(ValueError):
            check_switching_family((), (1,), "1/2")


if __name__ == "__main__":
    unittest.main()
