"""Finite controls for signed HIA increments and protected head assignment."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

if __package__:
    from .plasticity import NativeGate, Q, protected_target
else:
    from plasticity import NativeGate, Q, protected_target


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate = NativeGate()

    def test_native_exact_and_boundaries(self):
        for a in (0, 1, Q // 3, Q - 1, Q):
            for b in (0, Q // 2, Q):
                for t in (0, 1, Q // 3, Q // 2, Q - 1, Q):
                    self.assertEqual(self.gate.lerp(a, b, t), (a * (Q - t) + b * t) // Q)
                    self.assertEqual(self.gate.cap(a, b), (a * (Q - b)) // Q)

    def test_malformed(self):
        count = self.gate.native_calls
        for v in (False, -1, Q+1, np.uint64(0), 1.0):
            with self.assertRaises(ValueError):
                self.gate.cap(v, 0)
            with self.assertRaises(ValueError):
                self.gate.cap(0, v)
        self.assertEqual(self.gate.native_calls, count)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrong.base64"
            p.write_bytes(b"YWJj")
            with self.assertRaisesRegex(ValueError, "identity"):
                NativeGate(p)

    def test_interpolation(self):
        rng = np.random.default_rng(82103)
        a, b = rng.normal(size=(2, 4, 1025)).astype(np.float32)
        a[:, 0], b[:, 0] = -0.0, 0.0
        self.assertEqual(self.gate.mix(a, b, 0).tobytes(), a.tobytes())
        self.assertEqual(self.gate.mix(a, b, Q).tobytes(), b.tobytes())
        for t in (1, Q // 5, Q // 2, Q - 1):
            m = self.gate.mix(a, b, t)
            oracle = a.astype(float) + (b.astype(float) - a) * (t / Q)
            self.assertTrue(np.all((np.minimum(a, b) <= m) & (m <= np.maximum(a, b))))
            np.testing.assert_allclose(m, oracle, atol=2e-6, rtol=0)
        with self.assertRaises(ValueError):
            self.gate.mix(a, b.T, Q)
        with self.assertRaises(ValueError):
            self.gate.mix(a, b * np.nan, 0)

    def test_projection_and_admission(self):
        w = np.zeros((1, 3), dtype=np.float32)
        p = np.array([[1, 0, 0], [2, 0, 0]])
        x, y = [[1, 1, 1]], [[1]]
        goal = protected_target(w, x, y, p)
        np.testing.assert_array_equal(goal, [[0, .5, .5]])
        candidate, receipt = self.gate.edit(w, goal, x, y, p, penalty=2)
        self.assertTrue(receipt["accepted"])
        np.testing.assert_array_equal(candidate, [[0, .25, .25]])
        self.assertEqual(receipt["max_protected_shift"], 0)
        self.assertEqual(receipt["fraction_q24"], Q // 2)
        self.assertEqual(receipt["native_calls"], 3)
        limited, row = self.gate.edit(w, goal, x, y, p, budget=0.2)
        self.assertTrue(row["accepted"])
        self.assertLessEqual(float(np.linalg.norm(limited.astype(float))), .2)

    def test_reject_conflict_and_full_rank(self):
        w = np.zeros((1, 2), dtype=np.float32)
        x, y = [[1, 0]], [[1]]
        for p in (x, np.eye(2)):
            with self.assertRaisesRegex(ValueError, "unreachable"):
                protected_target(w, x, y, p)
        with self.assertRaisesRegex(ValueError, "unreachable"):
            protected_target(w, x+x, [[1], [-1]], np.empty((0, 2)))

    def test_rejection_copies_old(self):
        w = np.zeros((1, 2), dtype=np.float32)
        target = np.ones_like(w)
        x, y, p = [[1, 0]], [[1]], [[0, 1]]
        for opts in ({"budget": 0}, {"risk": Q}, {"confidence": 0}, {"tolerance": 0}):
            actual, row = self.gate.edit(w, target, x, y, p, **opts)
            self.assertFalse(row["accepted"])
            self.assertFalse(np.shares_memory(w, actual))
            np.testing.assert_array_equal(w, actual)
        self.assertFalse(self.gate.edit(w, -target, x, y, p)[1]["accepted"])
        for opts in ({"penalty": float("nan")}, {"budget": float("inf")}, {"tolerance": -1}):
            with self.assertRaises(ValueError):
                self.gate.edit(w, target, x, y, p, **opts)


if __name__ == "__main__":
    unittest.main(verbosity=2)
