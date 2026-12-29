"""Tests for the HIA finite-workflow experts and three-coefficient writer."""
import tempfile
import unittest

import numpy as np

from .audit_online import BASE, NativeAffine, online
from .expert_replay import execute
from .native_experts import ExpertCore, History, NP, V
from .native_switch import Switch, U


class NativeExperts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.core = ExpertCore(tmp.name)
        cls.switch = Switch(tmp.name)
        cls.affine = NativeAffine(tmp.name)

    def test_transition_order(self):
        history = History(self.core)
        result = np.stack([history.step(x) for x in [0, 1, 1, 0]])/V
        np.testing.assert_array_equal(result[:, 1], [.5, .5, .75, .75])
        np.testing.assert_array_equal(result[:, 0], [.25, .5, .625, .5])
        np.testing.assert_allclose(result[:, 2], [.4, .52, .616, .4928], rtol=0, atol=5.e-15)
        np.testing.assert_allclose(result[:, 5], [.01, .99, .99, .01], rtol=0, atol=2.e-15)

    def test_all_hazard_lengths(self):
        rng = np.random.default_rng(416)
        for y in ([0]*127, [1]*127, [i % 2 for i in range(127)], [1]*63+[0]*64,
                  rng.integers(0, 2, 127).tolist()):
            history = History(self.core)
            output = np.stack([history.step(x) for x in y])
            ref = np.array([[r[0][k] for k in BASE] for r in online(y, np.zeros((len(y), 2)))])
            np.testing.assert_allclose(output/V, ref, rtol=0., atol=1.e-10)
            for period in (128, 16):
                state = history.states[period]
                self.assertEqual(state.shape, (128, 2))
                self.assertEqual(int(state[0, 0]), V//period)
                self.assertEqual(int(state[-1, 1]), sum(y))
            with self.assertRaises(ValueError):
                history.step(0)

    def test_invalid_memory_and_labels(self):
        history = History(self.core)
        for bad in (2, -1, .5, True):
            with self.assertRaises(ValueError):
                history.step(bad)
        self.assertEqual(history.memory[0], 0)
        for invalid, period in ((np.array([[V, 1]], NP), 128), (np.array([[0, 0]], NP), 16),
                                (np.array([[V, 0]], NP), 32), (np.zeros((128, 2), NP), 16),
                                (np.zeros((), NP), 16), (np.array([[V, 0]], float), 16)):
            with self.assertRaises(ValueError):
                self.core.hazard(invalid, 0, period)

    def test_extreme_signed_scores(self):
        mass = np.ones(8, NP)
        mass[6] = U-7
        for sign in (-1, 1):
            out = self.core.factors(mass, np.zeros(6, NP), np.full(2, 4.*sign))
            self.assertTrue(sign*out[5] > 3*U)
            self.assertEqual(out[3], (1+8*sign)*U//2)
            self.assertEqual(out[4], (1+4*sign)*U//2)
        for bad in (4.01, -4.01, np.nan, np.inf):
            with self.assertRaises(ValueError):
                self.core.factors(mass, np.zeros(6, NP), np.full(2, bad))
        with self.assertRaises(ValueError):
            self.core.factors(mass+2, np.zeros(6, NP), np.zeros(2))
        with self.assertRaises(ValueError):
            self.core.factors(mass, np.full(6, V+1, NP), np.zeros(2))

    def test_prefix_unchanged(self):
        rng = np.random.default_rng(127)
        y = rng.integers(0, 2, 32).tolist()
        h = rng.uniform(-1, 1, (32, 64)).astype("<f4")
        basis = rng.uniform(-.05, .05, (2, 64)).astype("<f4")
        original = execute(self.core, self.switch, self.affine, y, h, basis)
        self.assertEqual(original[0].dtype, np.dtype("<i4"))
        self.assertEqual(original[0].shape, (32, 3))
        for cut in (1, 8, 17, 31):
            modified = y[:cut]+[1-z for z in y[cut:]]
            other = h.copy()
            other[cut:] *= -1
            changed = execute(self.core, self.switch, self.affine, modified, other, basis)
            for a, b in zip(original, changed, strict=True):
                np.testing.assert_array_equal(a[:cut], b[:cut])

    def test_rounding_bound(self):
        rng = np.random.default_rng(327)
        for _ in range(300):
            mass = rng.multinomial(U, np.full(8, .125)).astype(NP)
            six = rng.integers(0, V+1, 6, dtype=NP)
            features = rng.integers(-4*U, 4*U+1, 2, dtype=NP)/U
            out = self.core.factors(mass, six, features)
            expected = np.dot(mass.astype(float)/U, np.r_[out[6:], out[3:5]].astype(float)/U)
            self.assertLessEqual(abs(out[5]/U-expected), 6./U)
