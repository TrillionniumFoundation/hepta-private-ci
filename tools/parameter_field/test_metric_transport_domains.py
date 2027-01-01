"""Behavioral regressions for gradient domains and unresolved energy."""
import math
import unittest

import numpy as np
from scipy.linalg import lstsq

from .mergeable_readout import _norm2, leaf
from .metric_transport import (QuadraticPenalty, make_penalty, metric_objective,
                               metric_perturbation_bound, pullback_penalty, recover_metric)


class MetricDomainTests(unittest.TestCase):
    def zero_penalty(self, width=1):
        return make_penalty(np.zeros((1, width)), np.zeros((2, width)),
                            coordinate_id="x", penalty_id="zero")

    def test_tangent_and_full_gradient_have_separate_domains(self):
        summary = leaf([[0.]], [[0., 0.]], [0], "x")
        penalty = QuadraticPenalty(np.array([[1.]]), np.array([[1., 1.]]), 0., "x", "p")
        field, info = recover_metric(summary, penalty, coordinate_id="x")
        bound = metric_perturbation_bound(summary, penalty, field, coordinate_id="x",
            design_drift_bound=0., target_drift_bound=0., evidence_scope="full explicit panel")
        np.testing.assert_array_equal(field, [[0.], [0.]])
        self.assertAlmostEqual(bound["true_gradient_upper_bound"], math.sqrt(2))
        self.assertEqual(bound["tangent_gradient_upper_bound"], 0.)
        self.assertEqual(bound["gradient_bound_domain"], "full_output_space")
        self.assertEqual(bound["solution_domain"], "centered_output")
        self.assertAlmostEqual(bound["true_full_gradient_upper_bound"], math.sqrt(2))
        self.assertAlmostEqual(info["full_gradient_residual_fro"], math.sqrt(2))
        self.assertEqual(info["stationarity_residual_fro"], 0.)

    def test_unrepresentable_metric_energy_refuses(self):
        summary = leaf([[1.]], [[1e-180, -1e-180]], [0], "x")
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            metric_objective(summary, self.zero_penalty(), [[0.], [0.]], coordinate_id="x")

    def test_tiny_orthogonal_data_residual_cannot_disappear(self):
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            leaf([[1.], [0.]], [[0., 0.], [1e-180, -1e-180]], [0, 1], "x")

    def test_tiny_pulled_back_penalty_residual_refuses(self):
        penalty = make_penalty(np.eye(2), [[0., 1e-180], [0., -1e-180]],
                               coordinate_id="x", penalty_id="p")
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            pullback_penalty(penalty, [[1.], [0.]], source_coordinate_id="x", target_coordinate_id="y")

    def test_normal_tiny_and_zero_energy_remain_supported(self):
        self.assertEqual(_norm2(np.array([])), 0.)
        self.assertEqual(_norm2(np.zeros((3, 2))), 0.)
        tiny = leaf([[1.]], [[1e-150, -1e-150]], [0], "x")
        value = metric_objective(tiny, self.zero_penalty(), [[0.], [0.]], coordinate_id="x")
        self.assertGreater(value, 0.)
        self.assertAlmostEqual(value / 1e-300, 1., delta=1e-12)
        zero = leaf([[1.]], [[0., 0.]], [0], "x")
        self.assertEqual(metric_objective(zero, self.zero_penalty(), [[0.], [0.]], coordinate_id="x"), 0.)

    def test_subnormal_and_overflow_squared_norm_refuse(self):
        for value in (math.ldexp(1., -512), 1e308):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "floating-point domain"):
                _norm2(np.array([value]))

    def test_rank_truncation_cannot_report_false_zero_energy(self):
        summary = leaf(np.diag([1., 1e-3]), [[0., 0.], [1e-180, -1e-180]], [0, 1], "x")
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            recover_metric(summary, self.zero_penalty(2), coordinate_id="x",
                           rank_policy="closest_anchor", rcond=0.1)

    def test_final_half_energy_constant_domain_is_checked(self):
        summary = leaf([[0.]], [[0., 0.]], [0], "x")
        penalty = QuadraticPenalty(np.zeros((1, 1)), np.zeros((1, 2)),
                                   np.finfo(np.float64).tiny, "x", "p")
        with self.assertRaisesRegex(ValueError, "floating-point domain"):
            metric_objective(summary, penalty, [[0.], [0.]], coordinate_id="x")

    def test_accepted_pure_gauge_covers_raw_distance_and_energy(self):
        summary = leaf([[0.]], [[0., 0.]], [0], "x")
        penalty = QuadraticPenalty(np.array([[1.]]), np.zeros((1, 2)), 0., "x", "p")
        value = 5e-11
        bound = metric_perturbation_bound(summary, penalty, [[value], [value]],
            coordinate_id="x", design_drift_bound=0., target_drift_bound=0.,
            evidence_scope="explicit pure-gauge panel")
        distance, gap = math.sqrt(2)*value, value*value
        self.assertGreater(bound["solution_error_upper_bound"], 0.)
        self.assertGreater(bound["objective_gap_upper_bound"], 0.)
        self.assertLessEqual(distance, bound["solution_error_upper_bound"]*(1+3e-13))
        self.assertLessEqual(gap, bound["objective_gap_upper_bound"]*(1+3e-13))
        self.assertTrue(math.isclose(bound["gauge_violation_fro"], distance, rel_tol=3e-13))
        self.assertEqual(bound["projected_solution_error_upper_bound"], 0.)
        self.assertEqual(bound["projected_objective_gap_upper_bound"], 0.)
        self.assertEqual(bound["field_evaluation_domain"], "raw_supplied_field")

    def test_exact_centering_preserves_projected_and_raw_bounds(self):
        summary = leaf([[0.]], [[0., 0.]], [0], "x")
        penalty = QuadraticPenalty(np.array([[2.]]), np.array([[0.6, -0.6]]), 0., "x", "p")
        bound = metric_perturbation_bound(summary, penalty, [[0.25], [-0.25]],
            coordinate_id="x", design_drift_bound=0., target_drift_bound=0.,
            evidence_scope="explicit centered quadratic")
        self.assertEqual(bound["gauge_violation_fro"], 0.)
        self.assertEqual(bound["solution_error_upper_bound"], bound["projected_solution_error_upper_bound"])
        self.assertEqual(bound["objective_gap_upper_bound"], bound["projected_objective_gap_upper_bound"])
        self.assertTrue(math.isclose(bound["solution_error_upper_bound"], math.sqrt(2)*0.05,
                                     rel_tol=3e-13))
        self.assertTrue(math.isclose(bound["objective_gap_upper_bound"], 0.01, rel_tol=3e-13))

    def test_small_mixed_gauge_and_tangent_cover_known_zero_optimum(self):
        summary = leaf(np.zeros((1, 2)), np.zeros((1, 2)), [0], "x")
        factor = np.diag([2., 3.])
        penalty = QuadraticPenalty(factor, np.zeros((2, 2)), 0., "x", "p")
        field = np.array([[5e-11+1e-13, 4e-11-2e-13],
                          [5e-11-1e-13, 4e-11+2e-13]])
        projected = field-field.mean(axis=0, keepdims=True)
        bound = metric_perturbation_bound(summary, penalty, field, coordinate_id="x",
            design_drift_bound=0., target_drift_bound=0., evidence_scope="explicit mixed panel")
        self.assertGreater(bound["gauge_violation_fro"], 0.)
        self.assertGreater(bound["tangent_gradient_upper_bound"], 0.)
        for candidate, prefix in ((field, ""), (projected, "projected_")):
            distance = float(np.linalg.norm(candidate))
            gap = float(np.linalg.norm(factor @ candidate.T)**2/2)
            self.assertLessEqual(distance, bound[prefix+"solution_error_upper_bound"]*(1+3e-13))
            self.assertLessEqual(gap, bound[prefix+"objective_gap_upper_bound"]*(1+3e-13))
        self.assertGreater(np.linalg.norm(field), 100*bound["projected_solution_error_upper_bound"])

    def test_gauge_bounds_under_joint_drift_match_independent_raw_rows(self):
        rng = np.random.default_rng(6417)
        for case in range(24):
            features, outputs = 1+case % 3, 2+(case//3) % 3
            h = rng.normal(size=(6, features))
            y = rng.normal(size=(6, outputs))*0.1
            y -= y.mean(axis=1, keepdims=True)
            factor = np.diag(np.arange(1, features+1, dtype=float))
            rhs = rng.normal(size=(features, outputs))*0.2
            summary = leaf(h, y, range(6), "x")
            penalty = QuadraticPenalty(factor, rhs, 0., "x", "p")
            a, target = np.vstack((h, factor)), np.vstack((y, rhs))
            initial, _, _, _ = lstsq(a, target-target.mean(axis=1, keepdims=True), lapack_driver="gelsy")
            tangent = rng.normal(size=(outputs, features))*1e-4
            tangent -= tangent.mean(axis=0, keepdims=True)
            field = initial.T+tangent+rng.uniform(-4e-11, 4e-11, size=features)
            e, f = rng.normal(size=a.shape)*0.001, rng.normal(size=target.shape)*0.001
            bound = metric_perturbation_bound(summary, penalty, field, coordinate_id="x",
                design_drift_bound=np.linalg.norm(e, 2), target_drift_bound=np.linalg.norm(f),
                evidence_scope="entire raw generated panel "+str(case))
            true_a, true_target = a+e, target+f
            optimum, _, _, _ = lstsq(true_a, true_target-true_target.mean(axis=1, keepdims=True),
                                      lapack_driver="gelsy")
            optimum -= optimum.mean(axis=1, keepdims=True)
            projected = field.T-field.T.mean(axis=1, keepdims=True)
            optimum_energy = np.linalg.norm(true_a @ optimum-true_target)**2/2
            for candidate, prefix in ((field.T, ""), (projected, "projected_")):
                distance = np.linalg.norm(candidate-optimum)
                gap = np.linalg.norm(true_a @ candidate-true_target)**2/2-optimum_energy
                self.assertLessEqual(distance, bound[prefix+"solution_error_upper_bound"]+3e-12)
                self.assertLessEqual(gap, bound[prefix+"objective_gap_upper_bound"]+3e-12)
            gradient = true_a.T @ (true_a @ field.T-true_target)
            tangent_gradient = gradient-gradient.mean(axis=1, keepdims=True)
            self.assertLessEqual(np.linalg.norm(gradient), bound["true_gradient_upper_bound"]+3e-12)
            self.assertLessEqual(np.linalg.norm(tangent_gradient), bound["tangent_gradient_upper_bound"]+3e-12)


if __name__ == "__main__":
    unittest.main()
