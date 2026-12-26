"""Eight finite arithmetic/format checks; no fit, exp, model, archive, files or network."""
import struct
import unittest
from fractions import Fraction as F
import numpy as np
from pen_pair_critic import (
    MODEL_SHA, MAGIC, ARTIFACT_BYTES, predict_words, same_mu_intervals,
    evaluate_test, select_fixed_baseline, exact_counts,
)

LO, HI = [F(1), F(1, 16), F(1, 256)], [F(1), F(1, 8), F(1, 128)]


def constant_critic(intercepts):
    fields = [0.0]*192 + [1.0]*192
    for value in intercepts:
        fields += [0.0]*192 + [value]
    return MAGIC + bytes.fromhex(MODEL_SHA) + bytes.fromhex("11"*32) + struct.pack("<963d", *fields)


class FixedPenPairCases(unittest.TestCase):
    def test_01_identical_atoms_cancel_exactly_despite_interval_width(self):
        counts = [i % 3 for i in range(256)]
        self.assertEqual(same_mu_intervals(LO, HI, counts, counts), [(F(0), F(0))]*256)

    def test_02_signed_candidate_minus_baseline_interval(self):
        self.assertEqual(same_mu_intervals(LO, HI, [2]*256, [1]*256),
                         [(F(7, 128), F(31, 256))]*256)

    def test_03_constant_improvement_strict_with_all_vertices(self):
        self.assertEqual(same_mu_intervals(LO, HI, [0]*256, [2]*256),
                         [(F(-255, 256), F(-127, 128))]*256)

    def test_04_joint_correlation_is_not_product_of_marginals(self):
        labels = np.zeros((256, 2), dtype="u1")
        classes = np.ones((256, 4, 2), dtype="u1")
        classes[:128, 0, :] = 0
        classes[::2, 3, 0] = 0
        classes[1::2, 3, 1] = 0
        report = exact_counts(classes, labels)
        self.assertEqual(report["total_histograms"][0], [128, 0, 128])
        self.assertEqual(report["total_histograms"][3], [0, 256, 0])
        # Deliberately exact synthetic atom values for this algebra test only.
        exact = [F(1), F(1, 4), F(1, 16)]
        gate = evaluate_test(classes, labels, 0, exact, exact)
        self.assertEqual(gate["worst_moment_delta_upper"], F(-4593, 16384))
        self.assertEqual(gate["per_output_error_support"], [F(1, 512)]*2)
        self.assertFalse(gate["quality_passed"])

    def test_05_baseline_choice_only_fixed_calibration_rows(self):
        labels = np.zeros((128, 2), dtype="u1")
        classes = np.ones((128, 3, 2), dtype="u1")
        classes[:, 0, 0] = 0
        classes[:, 2, :] = 0
        words = [struct.pack("<d", x).hex() for x in (1.0, 0.25, 0.0625)]
        selected, sums = select_fixed_baseline(classes, labels, words)
        self.assertEqual((selected, sums), (2, [[32, 1], [128, 1], [8, 1]]))

    def test_06_predict_reference_wire_shape_and_first_tie(self):
        raw = constant_critic([0.25, 0.25, 0.5])
        self.assertEqual(len(raw), ARTIFACT_BYTES)
        choice, words = predict_words(raw, [0]*192)
        self.assertEqual(choice, 0)
        self.assertEqual(words, [struct.pack("<d", v).hex() for v in (0.25, 0.25, 0.5)])

    def test_07_invalid_scale_and_nonfinite_state_rejected(self):
        raw = bytearray(constant_critic([0.25, 0.5, 0.75]))
        raw[72+192*8:72+193*8] = struct.pack("<d", 0.0)
        with self.assertRaisesRegex(ValueError, "finite_reference_coefficients"):
            predict_words(bytes(raw), [0]*192)
        with self.assertRaisesRegex(ValueError, "finite_feature"):
            predict_words(constant_critic([0.25, 0.5, 0.75]), [0x7fc00000]*192)

    def test_08_wrong_count_atom_or_baseline_rejected(self):
        with self.assertRaisesRegex(ValueError, "fixed_test_pairs"):
            same_mu_intervals(LO, HI, [0]*255, [0]*255)
        with self.assertRaisesRegex(ValueError, "correct_count_atoms"):
            same_mu_intervals(LO, HI, [0]*256, [True]*256)
        with self.assertRaisesRegex(ValueError, "calibration_frozen_baseline"):
            evaluate_test(None, None, 3, LO, HI)


if __name__ == "__main__":
    unittest.main()
