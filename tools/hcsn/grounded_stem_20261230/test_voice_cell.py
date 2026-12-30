import io
import unittest

import numpy as np
from scipy.io import wavfile

from voice_law import WORDS, SOUNDS
from voice_cell import classify, temporal, MEMORY, align
from voice_eval import lock, decode, summary


class Voice(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(len(lock()), 64)

    def test_lexicon(self):
        self.assertEqual(len(WORDS), 10)
        for code, length, _ in WORDS:
            self.assertEqual(len(code), len(length))
            self.assertEqual(sum(length), 100)
            self.assertFalse(set(code)-set(SOUNDS))

    def test_constant(self):
        z = np.full((3, 17, len(SOUNDS)), 1.25)
        y = temporal(z)
        np.testing.assert_allclose(y[3], z, atol=1e-13, rtol=0)
        dp, fixed, bag = align(y)
        self.assertEqual(dp.shape, (7, 10))
        np.testing.assert_allclose(fixed[1], 1.25, atol=1e-12, rtol=0)
        np.testing.assert_allclose(bag[1], 1.25, atol=1e-12, rtol=0)
        self.assertTrue(np.all((dp[1] >= 1.25-1e-12) & (dp[1] < 1.26)))

    def test_theta(self):
        z = np.sin(np.arange(47)*.3)+1
        def direct(x):
            s, v, out = MEMORY.initial(), MEMORY.initial(), []
            for y in x:
                s = MEMORY.lowpass_step(s, .3, value=float(y))
                v = MEMORY.lowpass_step(v, .3, value=1.)
                out.append(MEMORY.output(s)/MEMORY.output(v))
            return np.array(out)
        oracle = (direct(z)+direct(z[::-1])[::-1])*.5
        np.testing.assert_allclose(temporal(z[None, :, None])[3, 0, :, 0], oracle,
                                   atol=1e-13, rtol=0)

    def test_input(self):
        for x in (np.zeros(1000), np.ones((240, 2)), np.full(1000, np.nan)):
            with self.assertRaises(ValueError):
                classify(x)
        f = io.BytesIO()
        wavfile.write(f, 16000, np.arange(256).astype("i2"))
        with self.assertRaises(ValueError):
            decode(f.getvalue())

    def test_decision(self):
        x = np.sin(np.arange(2400)*.41)
        a, vm = classify(x)
        self.assertEqual(a, classify(-.5*x)[0])
        self.assertEqual(len(vm["values"]), 11)
        y = np.arange(10)
        report = summary(y, np.r_[-1, y[1:]], y % 6, y)
        self.assertEqual((report["correct"], report["rejects"]), (9, 1))
