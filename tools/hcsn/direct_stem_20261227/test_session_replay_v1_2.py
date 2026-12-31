"""Regression cases for strict byte equality and non-optional runtime gates."""
import os
import subprocess
import sys
import unittest

import numpy as np
from .session_replay_v1_2 import (comparison, validate_source_pins,
    EXPECTED_SOURCE_PINS, NUMERIC_SOURCE_PINS, REPORTING_SOURCE_PINS)


class ReplayGateTests(unittest.TestCase):
    def test_signed_zero_is_not_byte_equal(self):
        actual = {"hidden": np.array([[[0.0]]], dtype=np.float32)}
        expected = {"hidden": np.array([[[-0.0]]], dtype=np.float32)}
        result = comparison(actual, expected, 0, 1, False)
        self.assertFalse(result["passed"])
        self.assertEqual(result["outputs"]["hidden"]["max_abs"], 0.0)

    def test_equal_values_with_changed_dtype_are_rejected(self):
        actual = {"hidden": np.array([[[.5]]], dtype=np.float64)}
        expected = {"hidden": np.array([[[.5]]], dtype=np.float32)}
        self.assertFalse(comparison(actual, expected, 0, 1, False)["passed"])
        actual["hidden"] = expected["hidden"].copy()
        self.assertTrue(comparison(actual, expected, 0, 1, False)["passed"])

    def test_optimized_python_rejected_before_loading_weights(self):
        result = subprocess.run(
            [sys.executable, "-O", "-m",
             "tools.hcsn.direct_stem_20261227.session_replay_v1_2",
             "--model", "not-a-model", "--output", "must-not-create"],
            capture_output=True, text=True, timeout=30,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("optimized Python runtime is not permitted", result.stderr)
        self.assertNotIn("FileNotFoundError", result.stderr)


class SourceStackTests(unittest.TestCase):
    def test_explicit_complete_v2_stack_is_accepted(self):
        self.assertEqual(len(NUMERIC_SOURCE_PINS), 5)
        self.assertEqual(len(REPORTING_SOURCE_PINS), 6)
        self.assertEqual(validate_source_pins(dict(EXPECTED_SOURCE_PINS)),
                         EXPECTED_SOURCE_PINS)

    def test_historical_v1_stack_is_not_silently_accepted(self):
        legacy = dict(EXPECTED_SOURCE_PINS)
        legacy.pop("failure_recording.py")
        legacy["qualify.py"] = "0551583b17a38c0348f281666d39126972b577301c2b0b0df7fd48d326c33075"
        legacy["qualification_helpers.py"] = "a560cfaf1dc2e348798bdc122d9306c675fb5ac9bbcc6113a2388576a37660c4"
        with self.assertRaises(RuntimeError):
            validate_source_pins(legacy)

    def test_every_numeric_source_change_is_rejected(self):
        for name in NUMERIC_SOURCE_PINS:
            changed = dict(EXPECTED_SOURCE_PINS)
            changed[name] = "0"*64
            with self.subTest(source=name), self.assertRaises(RuntimeError):
                validate_source_pins(changed)

    def test_every_reporting_source_change_is_rejected(self):
        for name in REPORTING_SOURCE_PINS:
            changed = dict(EXPECTED_SOURCE_PINS)
            changed[name] = "0"*64
            with self.subTest(source=name), self.assertRaises(RuntimeError):
                validate_source_pins(changed)

    def test_missing_and_extra_source_names_are_rejected(self):
        changed = dict(EXPECTED_SOURCE_PINS)
        changed.pop("failure_recording.py")
        with self.assertRaises(RuntimeError):
            validate_source_pins(changed)
        changed = dict(EXPECTED_SOURCE_PINS, unreviewed_source="0"*64)
        with self.assertRaises(RuntimeError):
            validate_source_pins(changed)


if __name__ == "__main__":
    unittest.main()


