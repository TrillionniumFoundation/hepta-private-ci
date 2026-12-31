"""Actual-model regression checks for unsupported profiles and numeric inputs."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import warnings

import numpy as np

from .model import HCSNConfig, Stem, parameter_manifest
from .owner import Owner


class ProfileTests(unittest.TestCase):
    def test_consistent_small_or_unbiased_manifests_are_rejected(self):
        for width, bias in ((4, False), (1, True), (2, True), (3, True), (4, True)):
            with self.subTest(width=width, bias=bias):
                config = HCSNConfig(width=width, layers=1, bias=bias)
                core = {spec["name"]: np.zeros(spec["shape"], dtype=np.float32)
                        for spec in parameter_manifest(config)}
                args = (config, core, np.zeros((28, width+7), dtype=np.float32),
                        np.array([1.]), np.array([1.]))
                if width < 4 or not bias:
                    with self.assertRaisesRegex(ValueError, "biased width >= 4"):
                        Stem(*args)
                else:
                    model = Stem(*args)
                    values, state, features = model.step(np.zeros(32))
                    self.assertTrue(np.isfinite(values).all() and np.isfinite(features).all())
                    self.assertEqual(state.cursor, 1)

    def test_finite_extreme_residual_scale_rejects_actual_forward_overflow(self):
        base = Stem.direct()
        core = dict(base.core)
        core["blocks.0.out.weight"] = np.zeros_like(core["blocks.0.out.weight"])
        core["blocks.0.out.bias"] = np.full(base.config.width, 2., dtype=np.float32)
        for scale in (1., 1e308):
            with self.subTest(scale=scale):
                model = Stem(replace(base.config, residual_scale=scale), core,
                             base.readout, base.rates, base.memory_weights)
                state = model.initial()
                before = (state.cursor, state.physical_time,
                          state.boundary.tobytes(), state.ready.tobytes(), state.memory.tobytes())
                if scale == 1.:
                    values, advanced, _ = model.step(np.zeros(32), state)
                    self.assertTrue(np.isfinite(values).all())
                    self.assertEqual(advanced.cursor, 1)
                else:
                    with np.errstate(over="ignore", invalid="ignore"):
                        with self.assertRaisesRegex(ValueError, "nonfinite residual hidden state"):
                            model.step(np.zeros(32), state)
                after = (state.cursor, state.physical_time,
                         state.boundary.tobytes(), state.ready.tobytes(), state.memory.tobytes())
                self.assertEqual(after, before)

    def test_complex_inputs_are_rejected_before_lossy_real_conversion(self):
        model = Stem.direct()
        _, state, _ = model.step(np.zeros(32))
        for imaginary in (0., .25):
            with self.subTest(imaginary=imaginary):
                inputs = np.zeros(32, dtype=np.complex128)
                inputs[7] = .1+imaginary*1j
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    with self.assertRaisesRegex(ValueError, "real numeric32 input required"):
                        model.step(inputs, state)
                self.assertEqual(caught, [])
                self.assertEqual(state.cursor, 1)
        values, continued, _ = model.step(np.zeros(32), state)
        self.assertTrue(np.isfinite(values).all())
        self.assertEqual(continued.cursor, 2)

    def test_owner_rejects_complex_before_hashing_and_preserves_same_sequence(self):
        with TemporaryDirectory() as directory, closing(Owner(Path(directory)/"profile.sqlite3")) as owner:
            owner.register("cell", "stem", Stem.direct())
            owner.begin("cell", "episode")
            for sequence, imaginary in enumerate((0., .25)):
                with self.subTest(imaginary=imaginary):
                    before = owner.db.execute("SELECT * FROM sessions").fetchall()
                    events = owner.db.execute("SELECT * FROM events").fetchall()
                    inputs = np.full(32, .1+imaginary*1j, dtype=np.complex128)
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always")
                        with self.assertRaisesRegex(ValueError, "before event hashing"):
                            owner.step("episode", sequence, inputs)
                    self.assertEqual(caught, [])
                    self.assertEqual(owner.db.execute("SELECT * FROM sessions").fetchall(), before)
                    self.assertEqual(owner.db.execute("SELECT * FROM events").fetchall(), events)
                    result = owner.step("episode", sequence, np.zeros(32))
                    self.assertEqual(result["sequence"], sequence)
                    self.assertTrue(np.isfinite(result["values"]).all())
                    self.assertEqual(owner.snapshot("episode")[1].cursor, sequence+1)
                    self.assertEqual(owner.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], sequence+1)


if __name__ == "__main__":
    unittest.main()
