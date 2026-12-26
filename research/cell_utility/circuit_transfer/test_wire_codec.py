from fractions import Fraction as Q
import unittest

import numpy as np

from laplace import D
from tree_messages import UP, header
from wire_codec import F, MODES, STEP, assess, certain, certificate, decode, encode


class TestCodec(unittest.TestCase):
    def test_frames(self):
        rng = np.random.default_rng(332)
        for data in (np.zeros(300), np.arange(100)/499, rng.normal(size=1000)):
            prefix = header(3, 1, 256, 0, 1, UP, 15)
            raw = prefix+data.astype("<f8").tobytes()
            for m in MODES:
                encoded = encode(raw, m)
                restored = decode(encoded, m, len(raw))
                self.assertLessEqual(len(encoded), len(raw))
                self.assertEqual(prefix, restored[:len(prefix)])
                if m in ("original", "lossless"):
                    self.assertEqual(restored, raw)
                else:
                    ref = np.frombuffer(restored, "<f8", offset=len(prefix))
                    np.testing.assert_allclose(ref, data, atol=5e-8, rtol=5e-4)
                with self.assertRaises(ValueError):
                    decode(encoded[:-1], m, len(raw))
        with self.assertRaises(ValueError):
            decode(encode(raw, "single"), "half", len(raw))

    def test_boundary(self):
        # k=1, gap=3. Equality in the sufficient bound does not guarantee a strict winner.
        self.assertFalse(certain(1, 3, (2*STEP)**2))
        self.assertTrue(certain(1, 3, (2*STEP)**2-1))
        self.assertFalse(certain(3, 6, 0))

    def test_integer_residual_and_rounded_actions(self):
        rng = np.random.default_rng(991)
        count = 0
        for _ in range(50):
            raw, solution = {}, np.zeros((2, D, 3))
            for i in range(2):
                n = rng.integers(1, 12, size=3)
                x = np.zeros((D, D), np.int64)
                b = np.zeros((D, 3), np.int64)
                x[-1, -1], b[-1] = n.sum(), n
                raw[i] = x, b
            p, q = (int(x[-1, -1])+20 for x, b in raw.values())
            exact = []
            for j in range(3):
                a, b = int(raw[0][1][-1, j]), int(raw[1][1][-1, j])
                exact.append((Q(q*a+16*b, p*q-256), Q(16*a+p*b, p*q-256)))
            ref = np.zeros_like(solution, dtype=np.int64)
            for j, pair in enumerate(exact):
                for i, value in enumerate(pair):
                    ref[i, -1, j] = round((F//STEP)*value)
                    solution[i, -1, j] = float(value)+rng.normal(0, 1e-6)
            approx, r2 = certificate(raw, 1, 16, solution)
            dyad = np.rint(solution*F).astype(object)
            oracle = max((p0*int(dyad[i, -1, j])-16*int(dyad[1-i, -1, j])
                          -F*int(raw[i][1][-1, j]))**2 for i, p0 in enumerate((p, q)) for j in range(3))
            self.assertEqual(oracle, r2)
            sample = np.zeros((1, D), np.int64)
            sample[0, -1] = 1
            for i in range(2):
                count += assess(sample, approx[i], ref[i], r2)[2]
        self.assertGreater(count, 60)

    def test_max_width(self):
        raw = {i: (np.full((D, D), 65536, np.int64), np.zeros((D, 2), np.int64)) for i in range(4)}
        z = np.full((4, D, 2), -8.)
        z[0] = 8
        _, r = certificate(raw, 63, 256, z)
        self.assertEqual(r, D*((65536*D+4+2*3*256)*8*F)**2)
