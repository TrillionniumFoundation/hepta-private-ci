from fractions import Fraction
import os
from types import SimpleNamespace
import unittest

import numpy as np
from tiny_story import Network, Tokens
import face as f


class Faces(unittest.TestCase):
    def test_integer_round_trip(self):
        a = np.array([[1.e-18, -.01], [0.5, 13.0]])
        v, den = f.as_scaled(a)
        self.assertTrue(all(Fraction(x, den) == Fraction(y) for x, y in zip(v.ravel(), a.ravel())))

    def test_certificate_disagreement(self):
        u = np.zeros((6, 64))
        u[:4, :4] = np.eye(4)
        labels = np.arange(4)
        theta = np.zeros((65, 64))
        theta[-1, :4] = 1+np.arange(3, -1, -1)/(8*f.Q)
        w = np.zeros((65, 4), dtype=int)
        proof = f.certify_binary(u, labels, theta, w)
        self.assertTrue(proof["exact"] and proof["double_conditional"])
        theta[0, 3] = .01
        self.assertFalse(f.certify_binary(u, labels, theta, w)["exact"])
        theta[0, 3] = 0
        theta[-1, :] -= 2
        self.assertFalse(f.certify_binary(u, labels, theta, w)["exact"])

    @unittest.skipUnless(os.getenv("TINY"), "pinned public files")
    def test_compiled_letters(self):
        m, t = Network(os.environ["TINY"]), Tokens(os.environ["TINY"])
        permuted = f.shuffled(m)
        np.testing.assert_equal(m.unembed, permuted.unembed)
        np.testing.assert_equal(m.embed[f.permutation()], permuted.embed)
        enc = f.p.ActionEncoder(m, t, "retail", 16)
        g = f.geometry(enc)
        rng = np.random.default_rng(2468)
        rows = [SimpleNamespace(x=tuple(rng.integers(0, 2, size=64))) for _ in range(28)]
        for mode in f.MODES:
            n = 129 if mode in ("joint", "shuffle") else 65
            w = rng.integers(-1000000, 1000000, size=(2, n, 16))
            pair = np.stack([g.compile(a, mode, 4)[0] for a in w])
            logits, readout = f.forward(enc, rows, mode, 4, w, pair)
            np.testing.assert_array_equal(logits.argmax(1), enc.labels[readout.argmax(1)])
        w = np.zeros((65, 16), dtype=np.int64)
        w[0, -1] = 1
        v = g.compile(w, "binary", 1)[0]
        self.assertTrue(f.certify_binary(m.unembed, enc.labels, v, w)["double_conditional"])
        np.testing.assert_array_equal(m.logits(np.stack([v[-1], v[-1]+v[0]])).argmax(1),
                                      enc.labels[[0, -1]])
