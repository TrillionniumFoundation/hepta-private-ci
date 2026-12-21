"""Independent original-F64 and exact-dyadic functional comparisons."""
import argparse
import ctypes
from fractions import Fraction
import io
import json
import math
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from prefilter import ConservativePrefilter, NativeGate128, MAX_DISTANCE2
from synthetic import fixture, load_reference, same_words


class PrefilterChecks(unittest.TestCase):
    reference = None
    native = None

    def make(self, cells=33, radius2=0.125):
        field, protected = fixture(self.reference, cells, radius2)
        adapter = ConservativePrefilter(field, protected, self.native)
        self.assertIsNone(adapter.disabled_reason)
        return field, adapter

    def compare(self, field, adapter, hidden, logits):
        old_hidden, old_logits = hidden.tobytes(), logits.tobytes()
        expected, info = field.apply(hidden, logits)
        fast_before = adapter.stats["fast_returns"]
        actual = adapter.apply_logits(hidden, logits)
        self.assertTrue(same_words(expected, actual))
        self.assertEqual(old_hidden, hidden.tobytes())
        self.assertEqual(old_logits, logits.tobytes())
        if adapter.stats["fast_returns"] > fast_before:
            self.assertFalse(info["active"].any())
        return actual, info

    def test_native_abi_extremes_tie_and_invalid(self):
        for q, c in [([0]*128, [0]*128), ([-32768]*128, [32767]*128)]:
            qb = ctypes.create_string_buffer(struct.pack("<128h", *q), 256)
            cb = ctypes.create_string_buffer(struct.pack("<128h", *c), 256)
            distance = sum((a-b)**2 for a, b in zip(q, c))
            for threshold in (-1, 0, distance, distance+1):
                expected = 2 if threshold < 0 else int(distance < threshold)
                self.assertEqual(int(self.native.function(qb, 256, cb, 256, threshold)), expected)
        buf = ctypes.create_string_buffer(bytes(256), 256)
        for args, expected in [((None, 0, None, 0, 0), 2),
                               ((buf, 255, buf, 256, 1), 2),
                               ((None, 257, buf, 256, 1), 1 << 32),
                               ((None, 256, buf, 256, 1), 2 << 32)]:
            self.assertEqual(int(self.native.function(*args)), expected)

    def test_all_outside_preserves_same_noncontiguous_array(self):
        field, adapter = self.make()
        hidden = np.full((3, 128), -4., dtype=np.float32)
        logits = np.zeros((3, 128), dtype=np.float32)[:, ::2]
        actual, _ = self.compare(field, adapter, hidden, logits)
        self.assertIs(actual, logits)
        self.assertEqual(adapter.stats["fast_returns"], 1)
        self.assertEqual(adapter.stats["native_calls"], 3*33)
        self.assertEqual(adapter.stats["fallback_calls"], 0)

    def test_strict_boundary_and_adjacent_f32_values_fall_back(self):
        for offset, active in [(np.nextafter(np.float32(1), np.float32(0)), True),
                               (np.float32(1), False),
                               (np.nextafter(np.float32(1), np.float32(2)), False)]:
            field, adapter = self.make(cells=1, radius2=1.)
            hidden = field.centers.astype(np.float32)
            hidden[0, 1] = offset
            actual, info = self.compare(field, adapter, hidden, np.zeros((1, 64), np.float32))
            self.assertEqual(bool(info["active"][0, 0]), active)
            self.assertEqual(adapter.stats["fallback_calls"], 1)
            self.assertEqual(adapter.stats["fast_returns"], 0)

    def test_integer_threshold_has_exact_upward_margin(self):
        field, adapter = self.make(cells=1)
        gamma = Fraction(132, (1 << 53)-132)
        a = Fraction.from_float(float(field.radii2[0]))/((1-gamma)*adapter.step**2)
        root = adapter.metadata["ceil_roots"][0]
        self.assertGreaterEqual(root*root*a.denominator, a.numerator)
        self.assertLess((root-1)**2*a.denominator, a.numerator)
        self.assertEqual(adapter.thresholds[0], min((root+12)**2, MAX_DISTANCE2+1))
        # Use an exact integer distance equal to the conservative threshold.
        hidden = field.centers.astype(np.float32)
        hidden[0, 1] = np.float32(float((root+12)*adapter.step))
        _, info = self.compare(field, adapter, hidden, np.zeros((1, 64), np.float32))
        self.assertFalse(info["active"].any())
        self.assertEqual(adapter.stats["fast_returns"], 1)

    def test_nearest_even_ties_and_exact_quantization_error(self):
        _, adapter = self.make(cells=1)
        hidden = np.zeros((1, 128), dtype=np.float32)
        hidden[0, :4] = np.array([2.5, 3.5, -2.5, -3.5])*float(adapter.step)
        quantized = adapter.quantize(hidden)
        self.assertEqual(quantized[0, :4].tolist(), [2, 4, -2, -4])
        for x, q in zip(hidden[0], quantized[0]):
            error = abs(Fraction.from_float(float(x))-int(q)*adapter.step)
            self.assertLessEqual(error, adapter.step/2)

    def test_out_of_range_and_large_finite_hidden_fall_back(self):
        field, adapter = self.make(cells=1)
        hidden = np.zeros((1, 128), dtype=np.float32)
        hidden[0, 0] = np.finfo(np.float32).max
        self.compare(field, adapter, hidden, np.zeros((1, 64), np.float32))
        self.assertEqual(adapter.stats["fallback_reasons"], {"quantization_range": 1})
        self.assertEqual(adapter.stats["native_calls"], 0)

    def test_large_and_subnormal_training_ranges(self):
        for scale in (np.finfo(np.float32).max, np.array([1], np.uint32).view(np.float32)[0]):
            centers = np.zeros((1, 128), np.float32)
            centers[0, 0] = scale
            protected = -centers.copy()
            field = self.reference.LocalParameterField(centers, [float(scale)**2/4], [0], [2.])
            adapter = ConservativePrefilter(field, protected, self.native)
            self.assertIsNone(adapter.disabled_reason)
            self.compare(field, adapter, -centers, np.zeros((1, 64), np.float32))
            self.assertEqual(adapter.stats["fast_returns"], 1)

    def test_nan_and_parent_errors_are_original_f64_errors(self):
        for bad_hidden, bad_logits in [(True, False), (False, True)]:
            field, adapter = self.make(cells=1)
            hidden = np.zeros((1, 128), np.float32)
            logits = np.zeros((1, 64), np.float32)
            if bad_hidden:
                hidden[0, 0] = np.nan
            if bad_logits:
                logits[0, 0] = np.nan
            with self.assertRaises(ValueError) as original:
                field.apply(hidden, logits)
            with self.assertRaises(ValueError) as wrapped:
                adapter.apply_logits(hidden, logits)
            self.assertEqual(str(original.exception), str(wrapped.exception))
            self.assertEqual(adapter.stats["fallback_calls"], 1)
            self.assertEqual(adapter.stats["native_calls"], 0)

    def test_native_status_and_exception_errors_fall_back(self):
        for status in (2, 1 << 32, 2 << 32, RuntimeError("injected native call failure")):
            field, adapter = self.make(cells=1)
            kwargs = {"side_effect": status} if isinstance(status, Exception) else {"return_value": status}
            with patch.object(self.native, "evaluate", **kwargs):
                self.compare(field, adapter, np.full((1, 128), -4., np.float32),
                             np.zeros((1, 64), np.float32))
            self.assertEqual(adapter.stats["native_errors"], 1)
            self.assertEqual(adapter.stats["native_calls"], 1)
            self.assertEqual(adapter.stats["fallback_reasons"], {"native_error": 1})

    def test_native_identity_rejection_falls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory)/"wrong.so"
            artifact.write_bytes(b"not the pinned ELF")
            unavailable = NativeGate128(artifact)
            self.assertIsNone(unavailable.function)
            field, protected = fixture(self.reference, cells=1)
            adapter = ConservativePrefilter(field, protected, unavailable)
            self.compare(field, adapter, np.full((1, 128), -4., np.float32),
                         np.zeros((1, 64), np.float32))
            self.assertEqual(adapter.stats["fallback_reasons"], {"native_unavailable": 1})

    def test_changed_field_invalidates_cache_and_preserves_correction(self):
        field, adapter = self.make(cells=1)
        hidden = np.zeros((1, 128), np.float32)
        hidden[0, 0] = 4.
        logits = np.zeros((1, 64), np.float32)
        field.radii2[0] = 16.
        actual, info = self.compare(field, adapter, hidden, logits)
        self.assertTrue(info["active"].any())
        self.assertNotEqual(float(actual[0, 0]), 0.)
        self.assertEqual(adapter.stats["fallback_reasons"], {"field_changed": 1})
        self.assertEqual(adapter.stats["native_calls"], 0)

    def test_unknown_arithmetic_contract_falls_back(self):
        field, adapter = self.make(cells=1)
        with patch.object(self.native, "arithmetic_ok", return_value=False):
            self.compare(field, adapter, np.full((1, 128), -4., np.float32),
                         np.zeros((1, 64), np.float32))
        self.assertEqual(adapter.stats["fallback_reasons"], {"arithmetic_contract": 1})

    def test_empty_large_batch_and_f64_input_use_original(self):
        for count, dtype in [(0, np.float32), (65, np.float32), (1, np.float64)]:
            field, adapter = self.make(cells=1)
            self.compare(field, adapter, np.full((count, 128), -4., dtype),
                         np.zeros((count, 64), np.float32))
            self.assertEqual(adapter.stats["fallback_calls"], 1)
            self.assertEqual(adapter.stats["native_calls"], 0)

    def test_non_f32_center_and_inactive_overflow_do_not_fast_return(self):
        field, protected = fixture(self.reference, cells=1)
        field.centers[0, 0] = 1.+2.**-30
        field.norms2 = np.sum(field.centers*field.centers, axis=1)
        adapter = ConservativePrefilter(field, protected, self.native)
        self.assertIsNotNone(adapter.disabled_reason)
        self.compare(field, adapter, np.full((1, 128), -4., np.float32),
                     np.zeros((1, 64), np.float32))
        tiny_field, protected = fixture(self.reference, cells=1, radius2=np.nextafter(0., 1.))
        tiny_adapter = ConservativePrefilter(tiny_field, protected, self.native)
        self.assertIsNotNone(tiny_adapter.disabled_reason)
        h, logits = np.full((1, 128), -4., np.float32), np.zeros((1, 64), np.float32)
        with np.errstate(over="raise", divide="raise"):
            with self.assertRaises(FloatingPointError):
                tiny_field.apply(h, logits)
            with self.assertRaises(FloatingPointError):
                tiny_adapter.apply_logits(h, logits)
        self.assertEqual(tiny_adapter.stats["fallback_calls"], 1)

    def test_capped_threshold_and_overlap_still_use_original(self):
        field, adapter = self.make(cells=1, radius2=2.**1000)
        self.assertEqual(adapter.thresholds[0], MAX_DISTANCE2+1)
        self.compare(field, adapter, np.full((1, 128), -4., np.float32),
                     np.zeros((1, 64), np.float32))
        self.assertEqual(adapter.stats["fallback_calls"], 1)
        field, adapter = self.make(cells=2, radius2=4.)
        hidden = field.centers[:1].astype(np.float32)
        logits = np.zeros((1, 64), np.float32)
        with self.assertRaises(ArithmeticError):
            field.apply(hidden, logits)
        with self.assertRaises(ArithmeticError):
            adapter.apply_logits(hidden, logits)
        self.assertEqual(adapter.stats["fallback_calls"], 1)

    def test_fixed_random_and_radial_adversarial_comparisons(self):
        field, adapter = self.make()
        rng = np.random.default_rng(20261221)
        radius = math.sqrt(float(field.radii2[0]))
        for index in range(64):
            if index % 2:
                hidden = rng.uniform(-7.5, 7.5, (1, 128)).astype(np.float32)
            else:
                direction = rng.normal(size=128)
                direction /= np.linalg.norm(direction)
                distance = radius*(1.+(-1 if index % 4 else 1)*2.**-22)
                hidden = (field.centers[index % 33]+distance*direction).astype(np.float32)[None, :]
            self.compare(field, adapter, hidden, rng.normal(size=(1, 64)).astype(np.float32))
        self.assertGreaterEqual(adapter.stats["fast_returns"], 32)
        self.assertGreaterEqual(adapter.stats["fallback_calls"], 32)


def run_suite(reference, native):
    PrefilterChecks.reference, PrefilterChecks.native = reference, native
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PrefilterChecks)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    return {"passed": result.wasSuccessful(), "tests_run": result.testsRun,
            "failures": len(result.failures), "errors": len(result.errors),
            "log": stream.getvalue()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native-artifact", type=Path, required=True)
    parser.add_argument("--field-source", type=Path, required=True)
    args = parser.parse_args()
    reference = load_reference(args.field_source)
    native = NativeGate128(args.native_artifact)
    if native.function is None:
        raise RuntimeError("the functional qualification requires the pinned native ELF: "+str(native.error))
    try:
        results = run_suite(reference, native)
        print(results.pop("log"), end="")
        print(json.dumps(results, sort_keys=True))
    finally:
        native.close()
    if not results["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
