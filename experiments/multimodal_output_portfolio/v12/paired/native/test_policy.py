"""Independent of the media cache. Requires g++ and NumPy."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from bridge import NativePlan, build
from planner import fit, plan


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.fn = build(cls.directory.name)
        rng = np.random.default_rng(117)
        cls.model = fit(rng.normal(size=(4096, 2, 4, 4)), rng.integers(4, size=(4096, 4)))
        cls.native = NativePlan(cls.fn, cls.model)
        cls.coarse = rng.normal(size=(256, 2, 4, 4))

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def compare(self, data, model, compiled, **kw):
        ref = plan(model, data, **kw)
        new = compiled(data, **kw)
        self.assertEqual(ref.keys(), new.keys())
        for name, item in new.items():
            if name in ("dynamic", "reallocate"):
                for a, b in zip(item, ref[name], strict=True):
                    np.testing.assert_array_equal(a, b)
            elif name == "static":
                np.testing.assert_array_equal(item, ref[name])
            else:
                np.testing.assert_allclose(item, ref[name], rtol=0, atol=2e-12)

    def test_profiles(self):
        for eta in (0., 3., 10.):
            for balanced in (False, True):
                for fixed in (False, True):
                    self.compare(self.coarse[::-1], self.model, self.native,
                                 eta=eta, balanced=balanced, commit_only=fixed)

    def test_exact_cut_ties(self):
        x = np.zeros((15, 2, 4, 4))
        x[:, :, :, 1] = self.model["edge"].T[:, None]
        self.compare(x, self.model, self.native)

    def test_equal_actions(self):
        model = {k: np.full_like(v, .25) for k, v in self.model.items()}
        self.compare(self.coarse[:4], model, NativePlan(self.fn, model))

    def test_invalid_input(self):
        for x in (self.coarse[:0], self.coarse[:, :, :, :3], np.full((1, 2, 4, 4), np.nan)):
            with self.assertRaises(ValueError):
                self.native(x)
        for eta in (-1., 11., float("nan")):
            with self.assertRaises(ValueError):
                self.native(self.coarse, eta=eta)
        with self.assertRaises(ValueError):
            NativePlan(self.fn, dict(self.model, prob=np.zeros((4, 16, 4))))


if __name__ == "__main__":
    unittest.main()
