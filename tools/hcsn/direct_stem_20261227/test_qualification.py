"""Bounded reference tests; Torch integration runs only where Torch exists."""
import importlib.util
import math
import tempfile
from pathlib import Path
import unittest

import numpy as np

from .qualification_reference import (
    block_reference, channels_scalar, frozen_inputs_v1, integrate_rates_scalar,
    protected_head_candidate, small_block_fixture_v1,
)


class ReferenceTests(unittest.TestCase):
    def test_zero_hit_closed_form(self):
        b, a, event = integrate_rates_scalar(.2, .4, 0., .8, .7, .3)
        target = (3*.2+9*.4)/16
        self.assertAlmostEqual(b, target+(.7-target)*math.exp(-.75*.8), places=13)
        self.assertAlmostEqual(a, 1+(.3-1)*math.exp(-.5*.8), places=13)
        self.assertEqual(event, 0.)

    def test_equilibrium_and_integrated_events(self):
        c, p, f, duration = .2, .8, .7, .91
        a = .5/(.5+f)
        b = (3*c+9*p+4*a*f)/16
        got = integrate_rates_scalar(c, p, f, duration, b, a)
        np.testing.assert_allclose(got, [b, a, a*f*duration], atol=2e-14, rtol=0)

    def test_channel_contact_and_bounds(self):
        np.testing.assert_array_equal(channels_scalar(0.), [0., 1., .625])
        for value in np.linspace(-5, 5, 101):
            self.assertTrue(all(0 <= x <= 1 for x in channels_scalar(value)))

    def test_integration_convergence_and_causal_prefix(self):
        fixture = small_block_fixture_v1()
        one, two = block_reference(fixture, 256), block_reference(fixture, 512)
        for name in one:
            np.testing.assert_allclose(one[name], two[name], atol=2e-11, rtol=0)
        changed = dict(fixture, inputs=fixture["inputs"].copy())
        changed["inputs"][:, 2:] *= -1
        later = block_reference(changed, 512)
        for name in one:
            np.testing.assert_array_equal(two[name][:, :2], later[name][:, :2])
        self.assertGreater(float(np.max(abs(two["hidden"][:, 2:]-later["hidden"][:, 2:]))), .01)

    def test_frozen_input_shape_box_reproducibility(self):
        one, two = frozen_inputs_v1(32), frozen_inputs_v1(32)
        self.assertEqual(one.shape, (4, 6, 32))
        self.assertEqual(one.dtype, np.dtype("float32"))
        self.assertTrue(np.isfinite(one).all())
        self.assertLessEqual(float(abs(one).max()), 1.)
        np.testing.assert_array_equal(one, two)

    def test_protected_edit_known_solution(self):
        result = protected_head_candidate(np.zeros((1, 1), np.float32), np.zeros(1, np.float32),
                                          np.asarray([[1.]]), np.asarray([2.]))
        self.assertTrue(result["accepted"])
        np.testing.assert_array_equal(result["weight"], [[.03125]])
        np.testing.assert_array_equal(result["bias"], [-.03125])
        np.testing.assert_array_equal(result["actual_anchor_shifts"], [0.])
        self.assertEqual(result["actual_new_shift"], .03125)

    def test_full_anchor_span_rejects_without_mutation(self):
        weight, bias = np.asarray([[.5]], np.float32), np.asarray([.25], np.float32)
        result = protected_head_candidate(weight, bias, [[0.], [1.]], [2.])
        self.assertFalse(result["accepted"])
        np.testing.assert_array_equal(weight, [[.5]])
        np.testing.assert_array_equal(bias, [.25])

    @unittest.skipUnless(importlib.util.find_spec("torch"), "Torch unavailable locally")
    def test_independent_rk4_against_upstream_block(self):
        from .qualification_helpers import qualify_small_block
        report = qualify_small_block()
        self.assertTrue(report["passed"], report)

    @unittest.skipUnless(importlib.util.find_spec("torch"), "Torch unavailable locally")
    def test_saved_head_candidate_exact_install_and_rollback(self):
        import torch
        from .head_patch import install_cpu, save_candidate
        model = torch.nn.Module()
        model.heads = torch.nn.ModuleDict({"ACT": torch.nn.Linear(1, 1)})
        with torch.no_grad():
            model.heads["ACT"].weight.zero_()
            model.heads["ACT"].bias.zero_()
        model.requires_grad_(False)
        candidate = protected_head_candidate([[0.]], [0.], [[1.]], [2.])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            save_candidate(path, "ACT", candidate, "a"*64, {"fixture": "b"*64})
            with self.assertRaises(ValueError):
                install_cpu(model, path, "c"*64, {"fixture": "b"*64})
            self.assertTrue(install_cpu(model, path, "a"*64, {"fixture": "b"*64})["bytes_exact"])
            with self.assertRaises(ValueError):
                install_cpu(model, path, "a"*64, {"fixture": "b"*64})
            self.assertTrue(install_cpu(model, path, "a"*64, {"fixture": "b"*64}, rollback=True)["bytes_exact"])
            np.testing.assert_array_equal(model.heads["ACT"].weight.numpy(), [[0.]])
            np.testing.assert_array_equal(model.heads["ACT"].bias.numpy(), [0.])


if __name__ == "__main__":
    unittest.main()

