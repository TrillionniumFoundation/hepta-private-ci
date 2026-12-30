"""Actual HX parameters, independent comparison matrices, and scope failures."""
from collections.abc import Sequence
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import warnings

import numpy as np
from scipy.linalg import expm

from . import joint_lowpass_admission as joint
from . import model as hx
from tools.hcsn.memory_feedback_20261229_r2 import admission as general

TOL = 2e-12


def actual_weights():
    return hx.radial_admission([[.3, -.7, 0], [.8, 0, -.9], [-.2, .2, .3]])["weights"]


def comparison_matrix(weights, rates, alpha):
    # Assemble the differential system directly, independently of the gate's
    # slack formulas. State order: all readiness, then cell-major memory modes.
    n, modes = len(weights), len(rates)
    matrix = [[Fraction(0) for _ in range(n * (modes + 1))]
              for _ in range(n * (modes + 1))]
    for i in range(n):
        matrix[i][i] = -Fraction(1, 2)
        for j in range(n):
            influence = Fraction(2189, 1600) * abs(Fraction(float(weights[i][j])))
            for k in range(modes):
                matrix[i][n + j * modes + k] = influence * Fraction(float(alpha[j][k]))
    for j in range(n):
        for k, rate in enumerate(rates):
            index = n + j * modes + k
            matrix[index][j] = Fraction(float(rate))
            matrix[index][index] = -Fraction(float(rate))
    return matrix


class JointLowpassAdmissionTests(unittest.TestCase):
    def test_positive_shared_bank_agrees_with_upstream_general_margin(self):
        self.assertEqual(hashlib.sha256(Path(general.__file__).read_bytes()).hexdigest(),
                         "9bf28761f84546900aff5c05349c8b0825fed8ea263522639b8a653c4ae792ff")
        weights = actual_weights()
        shared = [.125, .375, .5]
        record = joint.joint_lowpass_admission(weights, [.02, .5, 3.], [shared] * 3)
        reference = general.compile_margin(
            recovery=[Fraction(1, 2)] * 3, lower=[0] * 3,
            influence=[[hx.LIPSCHITZ * abs(Fraction(float(value))) for value in row]
                       for row in weights],
            rates=record["rates"], weights=record["alpha"][0],
            ready_weights=record["w"], gamma=record["c"], mode="lowpass")
        self.assertTrue(record["admitted"])
        self.assertEqual(reference["admitted"], record["admitted"])
        self.assertTrue(all(value > 0 for row in reference["beta"] for value in row))

    def test_actual_hx_weights_have_one_common_norm_across_admitted_updates(self):
        weights = actual_weights()
        rates, alpha = [.02, .5, 3.], [[1., 0, 0], [.25, .5, .25], [0, .25, .75]]
        record = joint.joint_lowpass_admission(weights, rates, alpha)
        unchanged_norm = joint.joint_lowpass_admission(np.zeros((3, 3)), rates, alpha)
        self.assertEqual((record["c"], record["w"], record["v"]),
                         (unchanged_norm["c"], unchanged_norm["w"], unchanged_norm["v"]))
        self.assertTrue(hx.admission(weights)["admitted"])
        rng = np.random.default_rng(291220261)
        for _ in range(24):
            values = hx.hazards(weights, rng.normal(size=3), rng.uniform(size=3))
            self.assertTrue(np.all(np.isfinite(values["hazard"])))
            self.assertTrue(np.all(np.abs(values["memory_jacobian"])
                                   <= float(hx.LIPSCHITZ) * np.abs(weights) + TOL))

    def test_independent_exact_matrix_columns_and_comparison_semigroup(self):
        weights = actual_weights()
        rates, alpha = [.02, .5, 3.], [[1., 0, 0], [.25, .5, .25], [0, .25, .75]]
        record = joint.joint_lowpass_admission(weights, rates, alpha)
        matrix = comparison_matrix(weights, rates, alpha)
        norm = record["w"] + tuple(value for row in record["v"] for value in row)
        for col in range(len(matrix)):
            self.assertLess(sum(norm[row] * matrix[row][col] for row in range(len(matrix))),
                            -record["c"] * norm[col])
        scaled = np.array([[float(norm[i] * matrix[i][j] / norm[j])
                            for j in range(len(matrix))] for i in range(len(matrix))])
        for duration in [0., .01, 1., 10., 100.]:
            flow = expm(duration * scaled)
            self.assertGreaterEqual(float(flow.min()), -TOL)
            self.assertLessEqual(float(flow.sum(axis=0).max()),
                                 math.exp(-float(record["c"]) * duration) + TOL)
        alternate = comparison_matrix(-weights / 2, rates, alpha)
        switched = np.array([[float(norm[i] * alternate[i][j] / norm[j])
                              for j in range(len(matrix))] for i in range(len(matrix))])
        product = expm(3 * switched) @ expm(2 * scaled)
        self.assertLessEqual(float(product.sum(axis=0).max()),
                             math.exp(-5 * float(record["c"])) + TOL)

    def test_actual_hazard_coupled_generator_and_lowpass_dini_bound(self):
        weights = hx.radial_admission([[.6, -.5], [.3, .7]])["weights"]
        rates, alpha = np.array([.02, 2.]), np.array([[.25, .75], [1., 0.]])
        record = joint.joint_lowpass_admission(weights, rates, alpha)
        v = np.array(record["v"], dtype=float)
        pairs = [(np.array([[.1, .9], [.4, .2]]), np.array([[.8, 0.], [.3, 1.]])),
                 (np.zeros((2, 2)), np.zeros((2, 2))),
                 (np.zeros((2, 2)), np.ones((2, 2)))]
        for q, other_q in pairs:
            h = hx.hazards(weights, [-.7, .4], (alpha * q).sum(axis=1))["hazard"]
            other_h = hx.hazards(weights, [-.7, .4], (alpha * other_q).sum(axis=1))["hazard"]
            for left, right in itertools.product(itertools.product([0., 1.], repeat=2), repeat=2):
                r, other_r = np.array(left), np.array(right)
                mismatch = np.abs(r - other_r)
                jump = np.where(mismatch != 0, -.5 - r * h - other_r * other_h,
                                r * other_r * np.abs(h - other_h))
                difference = q - other_q
                velocity = rates * (r[:, None] - q - other_r[:, None] + other_q)
                dini = np.where(difference != 0, np.sign(difference) * velocity,
                                np.abs(velocity))
                distance = mismatch.sum() + (v * np.abs(difference)).sum()
                derivative = jump.sum() + (v * dini).sum()
                self.assertLessEqual(float(derivative), -float(record["c"]) * distance + TOL)

    def test_slow_mode_reduces_joint_rate_and_defeats_readiness_rate_claim(self):
        fast = joint.joint_lowpass_admission([[.1]], [1.], [[1.]])
        slow = joint.joint_lowpass_admission([[.1]], [1e-8], [[1.]])
        self.assertEqual(fast["c"], Fraction(1, 20))
        self.assertEqual(slow["c"], Fraction(1e-8) / 20)
        self.assertLess(slow["c"], fast["c"])
        # With actual HX W=0 and shared readiness path, unequal memory states
        # decay exactly at lambda. The readiness 1/10 claim is already false.
        zero = joint.joint_lowpass_admission([[0.]], [1e-8], [[1.]])
        actual_ratio = math.exp(-1e-8)
        self.assertGreater(actual_ratio, math.exp(-.1))
        self.assertLessEqual(actual_ratio, math.exp(-float(zero["c"])))

    def test_zero_alpha_and_zero_columns_still_define_a_strict_norm(self):
        record = joint.joint_lowpass_admission(np.zeros((2, 2)), [.125, 1., 8.],
                                              [[1., 0, 0], [0, 0, 1.]])
        self.assertTrue(all(value > 0 for row in record["v"] for value in row))
        self.assertGreater(record["v"][0][1], 0)  # Difference only in an unobserved mode.
        self.assertTrue(all(value > 0 for value in record["margins"]["readiness_columns"]))
        self.assertTrue(all(value > 0 for row in record["margins"]["memory_columns"] for value in row))

    def test_subnormal_rate_retains_exact_positive_bound_and_finite_json(self):
        tiny = math.nextafter(0., 1.)
        record = joint.joint_lowpass_admission([[0.]], [tiny, sys.float_info.max], [[1., 0.]])
        self.assertGreater(record["c"], 0)
        self.assertEqual(record["c"], Fraction(tiny) / 20)
        self.assertEqual(float(record["c"]), 0.)
        self.assertGreater(record["v"][0][0], Fraction(sys.float_info.max))
        encoded = json.dumps(joint.json_record(record), allow_nan=False)
        restored = json.loads(encoded)
        self.assertEqual(Fraction(restored["c"]), record["c"])
        self.assertEqual(Fraction(restored["v"][0][0]), record["v"][0][0])

    def test_raw_convolution_is_rejected_and_cannot_reuse_the_bound(self):
        with self.assertRaisesRegex(ValueError, "unsupported profile"):
            joint.joint_lowpass_admission([[.2]], [.01], [[1.]], profile="raw-theta-convolution")
        self.assertTrue(hx.admission([[.2]])["admitted"])
        influence = float(hx.LIPSCHITZ) * .2
        raw = np.array([[-.5, influence], [1., -.01]])
        self.assertGreater(float(np.linalg.eigvals(raw).real.max()), 0.)
        # A raw mode driven by R=1 leaves the required memory box by t=2.
        self.assertGreater(-math.expm1(-.01 * 2) / .01, 1.)

    def test_invalid_profiles_and_inexact_mixture_normalization_are_rejected(self):
        cases = [([[0.]], [0.], [[1.]]), ([[0.]], [-1.], [[1.]]),
                 ([[0.]], [math.inf], [[1.]]), ([[0.]], [math.nan], [[1.]]),
                 ([[0.]], [], [[]]), ([[0.]], [1.] * 257, [[1.] + [0.] * 256]),
                 ([[0.]], [1.], [[-.1]]), ([[0.]], [1.], [[0.]]),
                 ([[0.]], [1.], [[1., 0.]]), ([[0.]], [1.], []),
                 ([[math.inf]], [1.], [[1.]]), ([[0., 0.]], [1.], [[1.]]),
                 ([[0.]], [1., 2., 3.], [[.1, .2, .7]])]
        self.assertEqual(sum([.1, .2, .7]), 1.)
        for weights, rates, alpha in cases:
            with self.subTest(weights=weights, rates=rates, alpha=alpha):
                with self.assertRaises(ValueError):
                    joint.joint_lowpass_admission(weights, rates, alpha)
        star = np.zeros((4, 4)); star[1:, 0] = .2
        self.assertTrue(np.all(.5 - float(hx.LIPSCHITZ) * np.abs(star).sum(axis=1) > .1))
        with self.assertRaisesRegex(ValueError, "column budget"):
            joint.joint_lowpass_admission(star, [1.], [[1.]] * 4)

    def test_changed_hx_identity_and_float_diagnostics_are_rejected(self):
        with patch.object(joint, "HX_MODEL_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "source identity"):
                joint.joint_lowpass_admission([[0.]], [1.], [[1.]])
        with self.assertRaises(TypeError):
            joint.json_record({"unqualified_float": math.inf})

    def test_numpy_integral_parameters_are_lossless_or_rejected(self):
        for value in [np.int64(2**53 + 1), np.uint64(2**53 + 1), np.uint64(2**64 - 1)]:
            with self.subTest(value=repr(value)):
                with self.assertRaisesRegex(ValueError, "lossy binary64"):
                    joint.joint_lowpass_admission([[0.]], [value], [[1.]])
        for value in [np.int64(2**53), np.uint64(2**63)]:
            record = joint.joint_lowpass_admission([[0.]], [value], [[1.]])
            self.assertEqual(record["rates"], (Fraction(int(value)),))

    def test_numpy_bool_and_complex_are_rejected_before_float_coercion(self):
        for value in [True, np.bool_(True), 1 + 2j, np.complex64(1 + 2j), np.complex128(1)]:
            cases = [([[value]], [1.], [[1.]]), ([[0.]], [value], [[1.]]),
                     ([[0.]], [1.], [[value]])]
            for weights, rates, alpha in cases:
                with self.subTest(value=repr(value), position=(weights, rates, alpha)):
                    with warnings.catch_warnings(record=True) as observed:
                        warnings.simplefilter("always")
                        with self.assertRaisesRegex(ValueError, "supported real scalar"):
                            joint.joint_lowpass_admission(weights, rates, alpha)
                    self.assertEqual(observed, [])

        class FloatOnly:
            def __float__(self):
                raise AssertionError("unsupported values must not be coerced")

        with self.assertRaisesRegex(ValueError, "supported real scalar"):
            joint.joint_lowpass_admission([[0.]], [FloatOnly()], [[1.]])

    def test_wide_floats_must_be_exactly_binary64(self):
        for value in [np.float16(.5), np.float32(.5), np.float64(.5), np.longdouble(.5)]:
            record = joint.joint_lowpass_admission([[0.]], [value], [[1.]])
            self.assertEqual(record["rates"], (Fraction(1, 2),))
        if np.finfo(np.longdouble).nmant > np.finfo(float).nmant:
            wide = np.longdouble(1) + np.finfo(np.longdouble).eps
            below_binary64 = np.longdouble(math.nextafter(0., 1.)) / 2
            for value in [wide, below_binary64]:
                with self.subTest(value=repr(value)):
                    self.assertNotEqual(Fraction(*value.as_integer_ratio()), Fraction(float(value)))
                    with self.assertRaisesRegex(ValueError, "lossy binary64"):
                        joint.joint_lowpass_admission([[0.]], [value], [[1.]])
        else:
            self.assertEqual(np.finfo(np.longdouble).nmant, np.finfo(float).nmant)

    def test_all_sizes_and_shapes_are_checked_before_scalar_conversion(self):
        class UntouchableSequence(Sequence):
            def __init__(self, size):
                self.size = size

            def __len__(self):
                return self.size

            def __getitem__(self, index):
                raise AssertionError("oversized inputs must not be read")

        cases = [(UntouchableSequence(129), [1.], [[1.]]),
                 ([[0.]], UntouchableSequence(257), [[1.]]),
                 ([[0.]], [1.], UntouchableSequence(2)),
                 ([[0., 0.], [0.]], [1.], [[1.], [1.]]),
                 ([[0., 0.], [0., 0.]], [1., 2.], [[1., 0.], [1.]]),
                 (np.zeros((1, 1, 1)), [1.], [[1.]]),
                 ([[0.]], np.ones((1, 1)), [[1.]]),
                 ([[0.]], [1.], np.ones((1, 1, 1)))]
        with patch.object(joint, "_binary64", side_effect=AssertionError("shape must be checked first")):
            for weights, rates, alpha in cases:
                with self.subTest(weights=type(weights).__name__, rates=type(rates).__name__):
                    with self.assertRaises(ValueError):
                        joint.joint_lowpass_admission(weights, rates, alpha)

    def test_unsized_iterables_are_rejected_without_consuming_them(self):
        def unreadable():
            raise AssertionError("unsized iterator must not be consumed")
            yield 0.

        cases = [(unreadable(), [1.], [[1.]]), ([[0.]], unreadable(), [[1.]]),
                 ([[0.]], [1.], unreadable()), ([unreadable()], [1.], [[1.]]),
                 ([[0.]], [1.], [unreadable()]), ([[0.]], itertools.repeat(1.), [[1.]])]
        for weights, rates, alpha in cases:
            with self.assertRaisesRegex(ValueError, "finite indexable"):
                joint.joint_lowpass_admission(weights, rates, alpha)


if __name__ == "__main__":
    unittest.main()
