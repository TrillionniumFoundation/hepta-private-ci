"""Five frozen synthetic functional groups; no dataset or quality selection."""
from fractions import Fraction
import unittest
from unittest.mock import patch

import numpy as np
import gaussian_probability_field as pf
from gaussian_decoupling_field import GaussianField

DETAILS = {}


def fixture(masses=(1.0, 1.0), readout=None):
    b = [[0.5, 0.25, 0.25], [0.25, 0.5, 0.25]] if readout is None else readout
    return GaussianField([[-1.0], [1.0]], masses, b, 1.0, 1.0, 1.0, 1.0)


def fraction_value(record):
    return Fraction(int(record["numerator"]), int(record["denominator"]))


class ProbabilityFieldChecks(unittest.TestCase):
    def test_01_rational_update(self):
        parent = fixture()
        x, y, weights = [[0.0], [0.0]], [0, 1], [1.0, 2.0]
        packet, counts_report = pf.responsibility_counts(parent, x, y, weights)
        expected_counts = np.array([[float(Fraction(2, 3)), float(Fraction(2, 3)), 0.0],
                                    [float(Fraction(1, 3)), float(Fraction(4, 3)), 0.0]])
        np.testing.assert_allclose(packet.values, expected_counts, atol=2e-15, rtol=0.0)
        candidate, report = pf.update_from_counts(parent, packet, 0.5)
        expected = [[Fraction(1, 2), Fraction(3, 8), Fraction(1, 8)],
                    [Fraction(9, 40), Fraction(13, 20), Fraction(1, 8)]]
        numeric = np.array([[float(value) for value in row] for row in expected])
        np.testing.assert_allclose(candidate.readout, numeric, atol=2e-15, rtol=0.0)
        np.testing.assert_array_equal(candidate.readout[:, 2], 0.5 * parent.readout[:, 2])
        self.assertAlmostEqual(packet.total_weight, 3.0)
        self.assertLessEqual(abs(report["surrogate_identity_residual"]), report["diagnostic_tolerance"])
        DETAILS["rational"] = {
            "expected_coefficients": [[str(value) for value in row] for row in expected],
            "actual_coefficients": candidate.readout.tolist(),
            "maximum_coefficient_error": float(np.max(np.abs(candidate.readout - numeric))),
            "count_report": counts_report, "update_report": report}

    def test_02_zero_mass_and_zero_weight(self):
        parent = fixture((1.0, 0.0))
        x, y = [[0.0], [0.5]], [0, 0]
        positive, positive_report = pf.responsibility_counts(parent, x, y, [1.0, 2.0])
        candidate, report = pf.update_from_counts(parent, positive, 0.25)
        np.testing.assert_array_equal(candidate.readout[1], parent.readout[1])
        np.testing.assert_array_equal(candidate.readout[0], [0.875, 0.0625, 0.0625])
        self.assertEqual(report["globally_zero_count_rows"], 1)
        self.assertEqual(positive_report["zero_gate_entries"], 2)
        zero, zero_report = pf.responsibility_counts(parent, x, y, [0.0, 0.0])
        merged, merge_report = pf.merge_counts([positive, zero])
        np.testing.assert_array_equal(merged.values, positive.values)
        unchanged, fit_report = pf.fit_probability_readout(parent, x, y, 0.25, [0.0, 0.0])
        np.testing.assert_array_equal(unchanged.readout, parent.readout)
        self.assertTrue(fit_report["zero_weight_noop"])
        self.assertIsNone(fit_report["mean_normalized_decoder_nll_before"])
        self.assertIsNone(fit_report["mean_normalized_decoder_nll_after"])
        self.assertEqual(fit_report["weighted_raw_log_score_before"], 0.0)
        self.assertEqual(fit_report["weighted_raw_log_score_after"], 0.0)
        self.assertEqual(fit_report["strong_kl_form_algebra_residual"], 0.0)
        DETAILS["zero_mass"] = {"positive_update": report, "zero_counts": zero_report,
                                "merge": merge_report, "zero_weight_fit": fit_report}

    def test_03_raw_nonuniform_shards(self):
        parent = fixture()
        original = parent.to_json()
        x = np.array([[-0.7], [-0.1], [0.4], [1.1]])
        y, weights = np.array([0, 1, 2, 0]), np.array([0.25, 3.0, 1.5, 2.0])
        full, _ = pf.responsibility_counts(parent, x, y, weights)
        first, _ = pf.responsibility_counts(parent, x[:2], y[:2], weights[:2])
        second, _ = pf.responsibility_counts(parent, x[2:], y[2:], weights[2:])
        merged, merge_report = pf.merge_counts([first, second])
        np.testing.assert_allclose(full.values, merged.values, atol=1e-14, rtol=0.0)
        self.assertEqual(merged.total_weight, 6.75)
        self.assertEqual(merged.sample_rows, 4)
        direct, direct_report = pf.update_from_counts(parent, full, 0.4)
        sharded, sharded_report = pf.update_from_counts(parent, merged, 0.4)
        np.testing.assert_allclose(direct.readout, sharded.readout, atol=1e-14, rtol=0.0)
        self.assertEqual(parent.to_json(), original)
        other_parent = fixture(readout=[[0.25, 0.5, 0.25], [0.5, 0.25, 0.25]])
        other, _ = pf.responsibility_counts(other_parent, x, y, weights)
        with self.assertRaises(ValueError):
            pf.update_from_counts(other_parent, full, 0.4)
        with self.assertRaises(ValueError):
            pf.merge_counts([first, other])
        DETAILS["shards"] = {
            "raw_weights": weights.tolist(), "merge_report": merge_report,
            "maximum_count_error": float(np.max(np.abs(full.values - merged.values))),
            "maximum_update_error": float(np.max(np.abs(direct.readout - sharded.readout))),
            "direct_report": direct_report, "sharded_report": sharded_report,
            "parent_unchanged": True}

    def test_04_outputs_descent_and_exact_bound(self):
        parent = fixture()
        x = np.array([[-1.0], [-0.25], [0.0], [0.6], [1.4]])
        y, weights = [0, 1, 2, 0, 1], [1.0, 0.25, 2.0, 0.0, 1.5]
        candidate, report = pf.fit_probability_readout(parent, x, y, 0.6, weights)
        tol = report["diagnostic_tolerance"]
        self.assertLessEqual(report["observed_raw_log_score_change"], tol)
        self.assertLessEqual(abs(report["strong_kl_form_algebra_residual"]), tol)
        self.assertLessEqual(report["weighted_normalized_decoder_nll_after"]
                             - report["weighted_normalized_decoder_nll_before"], tol)
        self.assertFalse(report["exact_floating_em_monotonicity_claim"])
        self.assertFalse(report["same_bsde_after_normalization_claim"])
        points = []
        for time in (0.0, 0.5, 1.0):
            before = pf.probability_outputs(parent, time, x)
            after = pf.probability_outputs(candidate, time, x)
            gap = float(np.min(after["probabilities"] - 0.6 * before["probabilities"]))
            self.assertGreaterEqual(gap, -2e-15)
            np.testing.assert_allclose(np.sum(after["probabilities"], axis=1), 1.0, atol=5e-12, rtol=0.0)
            np.testing.assert_allclose(np.sum(after["probability_z"], axis=1), 0.0, atol=1e-10, rtol=0.0)
            points.append({"time": time, "rows": len(x), "minimum_retention_gap": gap,
                           "before": before["diagnostics"], "after": after["diagnostics"]})
        certificate = pf.exact_coefficient_retention_bound(parent, candidate)
        floor = fraction_value(certificate["normalized_readout_floor"])
        bound = fraction_value(certificate["rational_nll_degradation_upper_bound"])
        self.assertGreater(floor, 0)
        self.assertLessEqual(floor, 1)
        self.assertGreaterEqual(float(floor), 0.6 - 2e-15)
        self.assertEqual(bound, (1 - floor) / floor)
        self.assertFalse(certificate["all_input_libm_proof"])
        self.assertFalse(certificate["blas_execution_proof"])
        DETAILS["outputs_and_descent"] = {"fit": report, "point_checks": points, "certificate": certificate}

    def test_05_admission_refusals(self):
        parent, x, y = fixture(), [[0.0], [0.5]], [0, 1]
        packet, _ = pf.responsibility_counts(parent, x, y)
        cases = []
        for retention in (True, 0.0, 1.0, -0.2, float("nan"), float("inf"), "0.5"):
            cases.append(("retention:" + repr(retention),
                          lambda retention=retention: pf.update_from_counts(parent, packet, retention)))
        for label_values in ([True, 1], [0.0, 1.0], [-1, 1], [0, 3], [0], [[0, 1]]):
            cases.append(("labels:" + repr(label_values),
                          lambda labels=label_values: pf.responsibility_counts(parent, x, labels)))
        for weight_values in ([-1.0, 1.0], [float("nan"), 1.0], [float("inf"), 1.0], [1.0], [True, 1.0]):
            cases.append(("weights:" + repr(weight_values),
                          lambda weights=weight_values: pf.responsibility_counts(parent, x, y, weights)))
        cases.extend([
            ("nonfinite_input", lambda: pf.responsibility_counts(parent, [[float("nan")], [0.0]], y)),
            ("state_dimension", lambda: pf.responsibility_counts(parent, [[0.0, 0.0], [0.0, 0.0]], y)),
            ("empty_input", lambda: pf.responsibility_counts(parent, np.empty((0, 1)), [])),
            ("boolean_input", lambda: pf.responsibility_counts(parent, [[False], [0.0]], y)),
            ("missing_packet", lambda: pf.update_from_counts(parent, None, 0.5)),
            ("empty_shard_list", lambda: pf.merge_counts([])),
            ("invalid_output_time", lambda: pf.probability_outputs(parent, -1.0, x)),
        ])
        for rows in ([[0.0, 0.5, 0.5], [0.25, 0.5, 0.25]],
                     [[-0.25, 0.75, 0.5], [0.25, 0.5, 0.25]],
                     [[0.5, 0.5, 0.5], [0.25, 0.5, 0.25]]):
            bad = parent.with_readout(rows)
            cases.append(("invalid_probability_rows:" + repr(rows),
                          lambda bad=bad: pf.responsibility_counts(bad, x, y)))
        for values, total in ((np.full((2, 3), np.nan), 1.0),
                              (np.full((2, 3), -1.0), 1.0),
                              (np.zeros((2, 3)), 1.0),
                              (packet.values, 0.0)):
            cases.append(("count_packet:" + repr(float(total)) + ":" + str(values[0, 0]),
                          lambda values=values, total=total: pf.ProbabilityCounts(
                              packet.parent_sha256, values, total, 2)))
        tiny = np.nextafter(0.0, 1.0)
        tiny_parent = fixture(readout=[[tiny, 0.5, 0.5], [tiny, 0.5, 0.5]])
        wide = np.longdouble(tiny) / np.longdouble(4)
        wide_supported = bool(wide != 0)
        if wide_supported:
            cases.extend([
                ("wide_weight_conversion_underflow", lambda: pf.responsibility_counts(
                    parent, x, y, np.full(2, wide, dtype=np.longdouble))),
                ("wide_count_conversion_underflow", lambda: pf.ProbabilityCounts(
                    packet.parent_sha256, np.full((2, 3), wide, dtype=np.longdouble), 0.0, 2)),
                ("wide_total_conversion_underflow", lambda: pf.ProbabilityCounts(
                    packet.parent_sha256, np.zeros((2, 3)), wide, 2)),
            ])
        extreme_packet = pf.ProbabilityCounts(
            packet.parent_sha256, [[1e-300, 1e100, 0.0], [0.0, 0.0, 0.0]], 1e100, 2)
        cases.extend([
            ("count_ratio_underflow", lambda: pf.update_from_counts(parent, extreme_packet, 0.5)),
            ("retained_coefficient_underflow", lambda: pf.update_from_counts(parent, packet, tiny)),
            ("positive_probability_underflow", lambda: pf.responsibility_counts(tiny_parent, x, [0, 0])),
            ("positive_count_underflow", lambda: pf.responsibility_counts(parent, x, y, [tiny, tiny])),
            ("weight_sum_overflow", lambda: pf.responsibility_counts(parent, x, y, [1e308, 1e308])),
        ])
        k_budget = GaussianField(np.zeros((1024, 1)), np.ones(1024), np.ones((1024, 1)), 1., 1., 1., 1.)
        k_over = GaussianField(np.zeros((1025, 1)), np.ones(1025), np.ones((1025, 1)), 1., 1., 1., 1.)
        d_over = GaussianField(np.zeros((1, 1025)), [1.], [[1.]], 1., 1., 1., 1.)
        v_budget = GaussianField([[0.]], [1.], np.full((1, 1024), 1 / 1024), 1., 1., 1., 1.)
        exact_over = GaussianField(np.zeros((257, 1)), np.ones(257),
                                   np.full((257, 257), 1 / 257), 1., 1., 1., 1.)
        noise_budget = GaussianField(np.zeros((1, 1024)), [1.], [[1.]], 1., 1., 1., 1.)
        changed_basis = GaussianField([[-2.], [1.]], [1., 1.], parent.readout, 1., 1., 1., 1.)
        field_2d = GaussianField([[-1., 0.], [1., 0.]], [1., 1.], parent.readout, 1., 1., 1., 1.)
        def small_output_budget():
            with patch.object(pf, "MAX_ARRAY", 8), \
                 patch.object(GaussianField, "evaluate", side_effect=AssertionError("allocation guard is late")), \
                 patch.object(GaussianField, "noise_fields", side_effect=AssertionError("allocation guard is late")):
                return pf.probability_outputs(field_2d, 0., np.zeros((2, 2)))
        cases.extend([
            ("small_probability_z_budget_before_allocation", small_output_budget),
            ("responsibility_array_budget", lambda: pf.responsibility_counts(
                k_budget, np.zeros((4097, 1)), np.zeros(4097, dtype=np.int64))),
            ("basis_axis_budget", lambda: pf.responsibility_counts(k_over, [[0.]], [0])),
            ("state_axis_budget", lambda: pf.responsibility_counts(d_over, np.zeros((1, 1025)), [0])),
            ("probability_array_budget", lambda: pf.responsibility_counts(
                v_budget, np.zeros((4097, 1)), np.zeros(4097, dtype=np.int64))),
            ("exact_coefficient_budget", lambda: pf.exact_coefficient_retention_bound(exact_over, exact_over)),
            ("base_noise_work_budget", lambda: pf.probability_outputs(noise_budget, 0., np.zeros((17, 1024)))),
            ("exact_basis_mismatch", lambda: pf.exact_coefficient_retention_bound(parent, changed_basis)),
        ])
        attempted = []
        for name, action in cases:
            attempted.append(name)
            with self.subTest(admission_case=name):
                with self.assertRaises(ValueError):
                    action()
        DETAILS["admission_refusals"] = {"attempted_cases": attempted, "case_count": len(attempted),
            "extended_precision_underflow_fixture_applicable": wide_supported,
            "extended_precision_dtype": str(np.dtype(np.longdouble))}


def suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(ProbabilityFieldChecks)
