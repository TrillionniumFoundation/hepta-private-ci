"""Regression cases for strict byte equality and non-optional runtime gates."""
import os
import subprocess
import sys
import unittest

import numpy as np
from .session_replay_v1_1 import comparison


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
             "tools.hcsn.direct_stem_20261227.session_replay_v1_1",
             "--model", "not-a-model", "--output", "must-not-create"],
            capture_output=True, text=True, timeout=30,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("optimized Python runtime is not permitted", result.stderr)
        self.assertNotIn("FileNotFoundError", result.stderr)


if __name__ == "__main__":
    unittest.main()

