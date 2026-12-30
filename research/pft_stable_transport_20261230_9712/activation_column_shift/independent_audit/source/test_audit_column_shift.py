"""Independent arithmetic and rejection controls; no experimental inputs."""
import argparse
from fractions import Fraction as F
from pathlib import Path
import tempfile
import unittest
import numpy as np
import audit_column_shift as a

class Controls(unittest.TestCase):
    def test_equal_logits_exact_one_seventh(self):
        r = a.probability_bounds([F(0)]*7, 3)
        self.assertEqual(r['probability'], (F(1, 7), F(1, 7)))
        self.assertFalse(r['unique_target_argmax']); self.assertTrue(r['probability_below_nine_tenths'])

    def test_high_and_low_target_probabilities(self):
        high = a.probability_bounds([F(10)]+[F(0)]*6, 0)
        low = a.probability_bounds([F(10)]+[F(0)]*6, 1)
        self.assertTrue(high['probability_ge_nine_tenths']); self.assertTrue(high['unique_target_argmax'])
        self.assertTrue(low['probability_below_nine_tenths']); self.assertFalse(low['unique_target_argmax'])

    def test_softmax_common_shift_invariance(self):
        row = [F(3), F(-2), F(1, 3)]
        self.assertEqual(a.probability_bounds(row, 0), a.probability_bounds([v+F(719, 11) for v in row], 0))

    def test_exponential_identity_and_factorization(self):
        self.assertEqual(a.exp_negative(F(0)), (F(1), F(1)))
        lo, hi = a.exp_negative(F(1)); x, y = a.exp_negative(F(2))
        self.assertLessEqual(max(lo*lo, x), min(hi*hi, y))
        self.assertGreater(lo, F(1, 3)); self.assertLess(hi, F(3, 8))

    def test_large_negative_exponent_tail(self):
        lo, hi = a.exp_negative(F(257, 2))
        self.assertEqual(lo, 0); self.assertEqual(hi, F(1, 1 << 128))

    def test_ulp_argmax_without_tolerance(self):
        x = np.nextafter(np.float32(1), np.float32(2))
        r = a.probability_bounds([np.float32(1), x], 1)
        self.assertEqual(r['margins'], [F(1, 1 << 23)])
        self.assertTrue(r['unique_target_argmax']); self.assertTrue(r['probability_below_nine_tenths'])

    def test_nonfinite_and_invalid_target_rejected(self):
        for x in [float('nan'), float('inf'), -float('inf')]:
            with self.assertRaises((ValueError, OverflowError)): a.probability_bounds([x, 0], 0)
        for target in [-1, 2, True]:
            with self.assertRaises(ValueError): a.probability_bounds([0, 1], target)
        with self.assertRaises(ValueError): a.exp_negative(F(-1))

    def test_exact_f32_normal_subnormal_and_signed_zero(self):
        x = np.array([0.0, -0.0, 1.0, -1.5, 2**-149, 2**-126], dtype=np.float32)
        integers, exponent = a.f32_integers(x)
        self.assertEqual([F(i)*F(2)**exponent for i in integers], [F(float(v)) for v in x])
        self.assertFalse(a.same_bytes(x[:1], x[1:2]))

    def test_exact_f32_difference_norm(self):
        old = np.array([1.0, 2**-149, -2.0], dtype=np.float32)
        new = np.array([np.nextafter(np.float32(1), np.float32(2)), 0.0, 1.0], dtype=np.float32)
        self.assertEqual(a.difference_norm_squared(old, new), F(9)+F(2)**-46+F(2)**-298)

    def test_physical_body_includes_lora_cross_term(self):
        base = np.eye(2, dtype=np.float32); b = np.array([[1], [2]], dtype=np.float32)
        factor = np.array([[1, 3]], dtype=np.float32)
        self.assertEqual(a.body_norm_squared(base, b, factor), F(66))
        self.assertEqual(a.body_norm_squared(base, np.zeros_like(b), factor), F(2))

    def test_norm_dtype_shape_and_nonfinite_rejections(self):
        with self.assertRaises(ValueError): a.f32_integers(np.array([1.0], dtype=np.float64))
        with self.assertRaises(ValueError): a.f32_integers(np.array([float('nan')], dtype=np.float32))
        with self.assertRaises(ValueError): a.difference_norm_squared(np.zeros(2, np.float32), np.zeros(3, np.float32))
        with self.assertRaises(ValueError): a.body_norm_squared(np.zeros((2, 2), np.float32), np.zeros((3, 1), np.float32), np.zeros((1, 2), np.float32))

    def test_floor_ulp_below_is_not_tolerated(self):
        below = np.nextafter(6.0, 0.0)
        self.assertLess(F(below), 6); self.assertFalse(bool(np.all(np.array([6.0, below]) >= 6)))

    def test_decimal_and_square_root_outward(self):
        for value in [F(-10, 3), F(-1, 10**40), F(0), F(13, 7)]:
            bound = a.decimal_bounds(value)
            self.assertLessEqual(F(bound['lower_decimal']), value); self.assertLessEqual(value, F(bound['upper_decimal']))
        lo, hi = a.ri.sqrt_bounds(F(2)); self.assertLessEqual(lo*lo, 2); self.assertGreaterEqual(hi*hi, 2)

    def test_artifact_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'x'; p.write_bytes(b'abc')
            rec = {'name': 'x', 'bytes': 3, 'sha256': a.sha(p)}
            a.verify_archive(p, rec); p.write_bytes(b'abd')
            with self.assertRaises(ValueError): a.verify_archive(p, rec)

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--out', type=Path, required=True); args = p.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Controls))
    a.write(args.out, {'schema': 'hepta.column_shift.independent_controls.v1', 'tests': result.testsRun,
        'failures': len(result.failures), 'errors': len(result.errors), 'skips': len(result.skipped),
        'success': result.wasSuccessful(), 'real_inputs_read': 0, 'model_forwards': 0,
        'audit_source_sha256': a.sha(a.__file__), 'test_source_sha256': a.sha(__file__), 'helper_sha256': a.sha(a.ri.__file__)})
    raise SystemExit(0 if result.wasSuccessful() else 1)
