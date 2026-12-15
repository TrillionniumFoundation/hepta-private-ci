"""Informative tail gradients must not inherit missing-only batch semantics."""
import math
import os
from pathlib import Path
import unittest

import numpy as np

from hepta_pred1.models import KINDS, Model
from hepta_cells.cfc import CfCModel
from patch_model import original_source

if os.environ.get("HEPTA_NORM_BASELINE") == "1":
    # Reverse exactly our one recorded change in memory, verified against the
    # original SHA256. CfC inherits the same method from this Model object.
    namespace = {"__name__": "pinned_original_norm_model"}
    exec(compile(original_source(Path(__file__).resolve().parent),
                 "pinned-original-models.py", "exec"), namespace)
    Model.fit_step = namespace["Model"].fit_step


def constant(kind, bias):
    factory = CfCModel if kind == "cfc" else Model
    model = factory(kind, 2, 1, 2, 2, 0)
    for value in model.params.values():
        value.fill(0)
    model.params["by"][:] = bias
    return model


class GradientNormTests(unittest.TestCase):
    def test_reject_late_nonfinite_gradient_and_preserve_empty_zero_semantics(self):
        model = constant("single_step", [0.0, 0.0])
        x, action, allowed = np.zeros((1, 2, 2)), np.zeros((1, 1)), [[True, False]]
        before = {group: {k: v.copy() for k, v in getattr(model, group).items()}
                  for group in ("params", "m", "v")}
        # A finite loss does not imply finite gradients. Python max(0, nan)
        # can yield zero, so validation must precede the maximum/zero shortcut.
        model.loss_and_grads = lambda *a, **k: (.125, {
            "earlier": np.zeros(1), "later": np.array([np.nan])})
        with self.assertRaises(FloatingPointError):
            model.fit_step(x, action, allowed)
        # Original sum-of-squares gave an empty coordinate group zero weight.
        model.loss_and_grads = lambda *a, **k: (.125, {
            "empty": np.empty(0), "zero": np.zeros(2)})
        self.assertEqual(model.fit_step(x, action, allowed), .125)
        self.assertEqual(model.steps, 0)
        for group, values in before.items():
            for key, value in values.items():
                np.testing.assert_array_equal(getattr(model, group)[key], value)

    def test_representable_tail_updates_empty_optimizer(self):
        x, action, allowed = np.zeros((1, 2, 2)), np.zeros((1, 1)), [[True, False]]
        for kind in (*KINDS, "cfc"):
            with self.subTest(kind=kind):
                model = constant(kind, [700.0, 0.0])
                loss, gradients = model.loss_and_grads(x, action, allowed)
                tail = gradients["by"][1]
                self.assertGreater(loss, 0)
                self.assertGreater(math.hypot(*gradients["by"]), 0)
                self.assertEqual(float(np.sum(gradients["by"]**2)), 0)
                model.fit_step(x, action, allowed)
                self.assertEqual(model.steps, 1)
                self.assertLess(model.params["by"][1], 0)
                # First Adam moment correction recovers this scalar gradient;
                # its squared second moment is below float64 representation.
                expected = -0.003*tail/1e-8
                self.assertTrue(math.isclose(model.params["by"][1], expected, rel_tol=1e-12))

    def test_tiny_informative_batch_advances_existing_momentum(self):
        x, action, allowed = np.zeros((1, 2, 2)), np.zeros((1, 1)), [[True, False]]
        for kind in (*KINDS, "cfc"):
            with self.subTest(kind=kind):
                model = constant(kind, [0.0, 0.0])
                model.fit_step(x, action, allowed)
                self.assertEqual(model.steps, 1)
                previous_m = model.m["by"].copy()
                self.assertTrue(np.all(previous_m != 0))
                model.params["by"][:] = [700.0, 0.0]
                loss, gradients = model.loss_and_grads(x, action, allowed)
                self.assertGreater(loss, 0)
                self.assertTrue(np.any(gradients["by"] != 0))
                model.fit_step(x, action, allowed)
                self.assertEqual(model.steps, 2)
                self.assertGreater(model.params["by"][0], 700.0)
                self.assertLess(model.params["by"][1], 0.0)
                np.testing.assert_allclose(model.m["by"], previous_m*.9, rtol=1e-14, atol=0)


if __name__ == "__main__":
    unittest.main()
