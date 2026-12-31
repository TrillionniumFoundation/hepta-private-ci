"""Small independent checks for sign constraints and stored-weight rejection."""
import json
import unittest

import numpy as np
from scipy.optimize import linprog

from .guard import certify, materialize, score
from .lp import build_problem, fit_candidates, SOLVER_OPTIONS


class MarginTaskTests(unittest.TestCase):
    lp_calls = 0

    def test_sign_edit_has_room_when_old_value_constraints_do_not(self):
        h = np.zeros((3, 24))
        h[0, :2], h[1, 0], h[2, 1] = (1., -.5), 1., 1.
        w = np.zeros(24)
        w[:2] = 1.
        prior = materialize(w, np.ones(24))
        fields, info = fit_candidates(h, [-1, 1, 1],
                                     ["static", "markov", "forced"], prior)
        type(self).lp_calls += info["actual_lp_calls"]
        chosen = fields["p100"]
        predicted = np.where(score(chosen, h) > 0, 1, -1)
        np.testing.assert_array_equal(predicted, [-1, 1, 1])
        self.assertTrue(info["candidates"]["p100"]["admitted"])
        self.assertEqual(info["candidates"]["p100"]["training_protected_prediction_changes"], 0)
        # The edit row lies in the protected span, so exact old-value preservation
        # would preserve its old positive score instead.
        np.testing.assert_array_equal(h[0], h[1] - .5*h[2])
        self.assertGreater(float(score(prior, h[0])), 0.)

    def test_shared_feature_opposite_label_keeps_unavoidable_hinge(self):
        x = np.zeros((3, 24))
        x[0, 0], x[1, 0], x[2, 1] = 1., 1., 1.
        beta0 = np.zeros(24)
        beta0[:2] = 1.
        y = np.array([-1., 1., 1.])
        edit = np.array([True, False, False])
        c, a, b, bounds, _, _ = build_problem(x, y, edit, beta0, x @ beta0, 1.)
        result = linprog(c, A_ub=a, b_ub=b, bounds=bounds,
                         method="highs-ds", options=SOLVER_OPTIONS)
        type(self).lp_calls += 1
        self.assertTrue(result.success)
        # Hard protected margin 1.1 forces beta[0]>=1.1.
        # Static hinge>=2.1; two coordinates each move by .1, costing .002.
        self.assertAlmostEqual(result.fun, 2.102, places=7)
        self.assertGreater(result.x[0], 0.)

    def test_f32_cancellation_cannot_claim_a_positive_margin(self):
        beta = np.zeros(24)
        beta[:2] = (1e8, 1e8 + 1.)
        field = materialize(beta, np.ones(24))
        prior = materialize(np.zeros(24), np.ones(24))
        h = np.zeros((1, 24))
        h[0, :2] = (-1., 1.)
        result = certify(field, prior, h, [1], [1e-4], np.ones(24), 1e10)
        self.assertEqual(float(score(field, h)[0]), 0.)
        self.assertFalse(result["exact_stored_margin_pass"])
        self.assertTrue(result["observed_readout_values_inside_error_bounds"])

    def test_f32_materialized_metric_is_checked(self):
        old, updated = np.zeros(24), np.zeros(24)
        old[0], updated[0] = 1., 1.00000006
        prior, candidate = materialize(old, np.ones(24)), materialize(updated, np.ones(24))
        h = np.zeros((1, 24))
        h[0, 0] = 1.
        result = certify(candidate, prior, h, [1], [1e-4], np.ones(24), 6.5e-8)
        self.assertTrue(result["exact_stored_margin_pass"])
        self.assertFalse(result["stored_metric_budget_pass"])

    def test_complex_inputs_are_rejected_before_conversion(self):
        with self.assertRaises(ValueError):
            materialize(np.ones(24, dtype=complex), np.ones(24))
        prior = materialize(np.zeros(24), np.ones(24))
        with self.assertRaises(ValueError):
            certify(prior, prior, np.ones((1, 24), dtype=complex),
                    [1], [1e-4], np.ones(24), 4.)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(MarginTaskTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps(dict(success=result.wasSuccessful(), tests=result.testsRun,
                          actual_lp_calls=MarginTaskTests.lp_calls,
                          actual_core_calls=0, registered_seeds_used=0)))
    raise SystemExit(0 if result.wasSuccessful() else 1)
