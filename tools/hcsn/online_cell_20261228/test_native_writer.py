"""Run with the pinned HIA compiler on Linux x86-64."""
import tempfile
import unittest

import numpy as np

from .native_writer import NativeAffine, Switch, U, project


class NativeWriter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.core = NativeAffine(tmp.name)
        cls.switch = Switch(tmp.name)

    def test_clip_symmetry(self):
        prior = np.full(8, U//8, dtype="<i8")
        p = np.array([-3., 0., .001, .125, .875, .999, 1., 4.])
        for t in (1, 126):
            good = self.switch.step(prior, p, 1, t)
            bad = self.switch.step(prior, 1-p, 0, t)
            np.testing.assert_array_equal(good, bad)
            self.assertTrue(np.all(good[:3] == good[0]))
            self.assertTrue(np.all(good[-3:] == good[-1]))

    def test_boundaries(self):
        prior = np.full(8, U//8, dtype="<i8")
        p = np.full(8, .5)
        np.testing.assert_array_equal(self.switch.step(prior, p, 0, 1), prior)
        calls = self.switch.calls
        for args in ((p, p, 1, 1), (prior, p[:-1], 1, 1), (prior*0, p, 1, 1),
                     (prior+2, p, 1, 1), (prior, p, 1, 0), (prior, p, 1, 127),
                     (prior, p, -1, 2), (prior, p+np.inf, 1, 1), (prior, p+np.nan, 1, 1)):
            with self.assertRaises(ValueError):
                self.switch.step(*args)
        self.assertEqual(calls, self.switch.calls)

    def test_native_history(self):
        rng = np.random.default_rng(728)
        prior = np.full(8, U//8, dtype="<i8")
        for t in range(1, 127):
            prior = self.switch.step(prior, rng.uniform(-1, 2, 8), t % 2, t)
            self.assertLessEqual(abs(int(prior.sum())-U), 8)
            self.assertTrue(np.all(prior > 0))

    def test_suffix(self):
        rng = np.random.default_rng(81)
        obs = rng.integers(0, 2, 32).tolist()
        h = rng.uniform(-1., 1., (32, 64)).astype("<f4")
        basis = rng.uniform(-.05, .05, (2, 64)).astype("<f4")
        initial = project(self.core, self.switch, obs, h, basis)
        for cut in (1, 8, 16, 31):
            changed = obs[:cut]+[1-x for x in obs[cut:]]
            altered = h.copy()
            altered[cut:] *= -1
            actual = project(self.core, self.switch, changed, altered, basis)
            for i in (0, 1, 2, 3, 4, 6):
                np.testing.assert_array_equal(initial[i][:cut], actual[i][:cut])
