"""Numerical and semantic checks for the ACT enclosure and compilation."""
import math
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.special import ndtr

import reachability as r


class Certificates(unittest.TestCase):
    def test_cancellation_dot_contains_exact_rational(self):
        a = [2.0 ** 53, 1.0, -(2.0 ** 53), 2.0 ** -100]
        b = [1.0, 1.0, 1.0, 2.0 ** -100]
        lo, hi = r.dot_interval(a, b)
        exact = sum(Fraction(x) * Fraction(y) for x, y in zip(a, b, strict=True))
        self.assertLessEqual(Fraction(lo), exact)
        self.assertGreaterEqual(Fraction(hi), exact)

    def test_norm_upper_contains_exact_square_sum(self):
        for values in ([0.0], [3.0, 4.0], [1e-150, 1e150, -2.0], [1.0] * 769):
            bound = r.norm_up(values)
            exact = sum(Fraction(x) ** 2 for x in values)
            self.assertGreaterEqual(Fraction(bound) ** 2, exact)

    def test_auxiliary_box_encloses_corners_and_gelu(self):
        rng = np.random.default_rng(719)
        w = rng.normal(size=(8, 772)).astype(np.float32).astype(float)
        b = rng.normal(size=8).astype(np.float32).astype(float)
        x = rng.normal(size=768).astype(np.float32).astype(float)
        intervals = r.hidden_intervals(w, b, x)
        for mask in range(16):
            aux = [2.0 if mask & (1 << j) else 0.0 for j in range(4)]
            for j in range(8):
                z = sum(Fraction(float(a)) * Fraction(float(c))
                        for a, c in zip(w[j], list(x) + aux, strict=True)) + Fraction(float(b[j]))
                exact_relu = max(z, Fraction(0))
                self.assertLessEqual(Fraction(float(intervals[j, 0])), exact_relu - Fraction(2, 5))
                self.assertGreaterEqual(Fraction(float(intervals[j, 1])), exact_relu)
                gelu = float(z) * ndtr(float(z))
                self.assertLessEqual(intervals[j, 0], gelu)
                self.assertGreaterEqual(intervals[j, 1], gelu)

    def test_margin_bound_covers_adversarial_weight_directions(self):
        h = np.array([[1.0, 2.0], [-3.0, -1.0], [4.0, 5.0]])
        w = np.array([[1.0, -2.0, 3.0], [-1.0, 2.0, -3.0]])
        b = np.array([2.0, -2.0])
        result = r.action_bound(h, w, b, 3)
        for mask in range(8):
            x = np.array([v[int(bool(mask & (1 << j)))] for j, v in enumerate(h)])
            radius = 0.005 * np.linalg.norm(w)
            worst = np.array([-x, x]) * radius / (math.sqrt(2) * np.linalg.norm(x))
            actual = ((w + worst)[0] - (w + worst)[1]) @ x + b[0] - b[1]
            self.assertGreaterEqual(actual, result["final_margin_lower"])

    def test_compiled_rule_exact_decisions_and_save_reload(self):
        rng = np.random.default_rng(56)
        t = r.compiled_rule(rng.normal(size=(256, 772)), rng.normal(size=256),
                            rng.normal(size=(2, 256)), rng.normal(size=2))
        x = rng.normal(size=(101, 772))
        x[:, 768] = np.linspace(0, 1, 101)
        out = r.forward(t, x)
        expected = 3 * x[:, 768] - 2.5
        np.testing.assert_allclose(out[:, 0] - out[:, 1], expected, rtol=0, atol=1e-15)
        np.testing.assert_array_equal(out[:, 0] > out[:, 1], expected > 0)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "component.safetensors"
            r.write_component(path, t)
            np.testing.assert_array_equal(r.forward(r.read_safetensors(path), x), out)


if __name__ == "__main__":
    unittest.main()
