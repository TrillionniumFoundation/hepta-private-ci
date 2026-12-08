"""The deployed sampler shares the law without computing training transports."""

import unittest
from unittest.mock import patch

import torch

from .sampled_hepta_core_v3 import SampledHeptaCore
from .sampled_hepta_inference_v3 import sample_interval_forward
from .sampled_hepta_torch_v3 import sample_interval


class SampledForwardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def inputs(self, mu=.3, sigma=.7):
        return tuple(torch.tensor(value, dtype=torch.float64) for value in (.1, 1., mu, sigma, .8, 0.))

    def test_forward_matches_training_samples_without_returning_scores(self):
        inputs = self.inputs()
        z = torch.tensor([-2., -.4, .4, 2.], dtype=torch.float64)
        u = torch.tensor([.5, .95, .7, .5], dtype=torch.float64)
        training = sample_interval(*inputs, gaussian=z, uniform=u)
        with torch.no_grad():
            deployed = sample_interval_forward(*inputs, gaussian=z, uniform=u)
        self.assertTrue(torch.equal(training.voltage, deployed.voltage))
        self.assertTrue(torch.equal(training.hit, deployed.hit))
        torch.testing.assert_close(training.hit_probability, deployed.hit_probability, rtol=0, atol=1e-15)
        self.assertFalse(deployed.voltage.requires_grad)
        self.assertFalse(hasattr(deployed, "log_hit_mass"))
        self.assertFalse(bool(deployed.diagnostic_probability_saturated.any()))

    def test_saturated_diagnostic_is_recorded_without_changing_bridge_draw(self):
        z, u = torch.tensor(0., dtype=torch.float64), torch.tensor(.5, dtype=torch.float64)
        for mu, expected_hit in ((30., True), (-30., False)):
            with torch.no_grad():
                result = sample_interval_forward(*self.inputs(mu=mu, sigma=.1), gaussian=z, uniform=u)
            self.assertEqual(bool(result.hit), expected_hit)
            self.assertTrue(bool(result.diagnostic_probability_saturated))
            self.assertEqual(float(result.voltage), 0. if expected_hit else .1 + mu * .8)
            with self.assertRaises((ValueError, FloatingPointError)):
                sample_interval(*self.inputs(mu=mu, sigma=.1), gaussian=z, uniform=u)

    def test_all_core_modes_replay_without_training_operator_or_global_rng(self):
        x = torch.linspace(-.2, .2, 12, dtype=torch.float64).reshape(2, 3, 2)
        for mode in ("dual", "single", "no_adaptation", "ordinary"):
            torch.manual_seed(33); core = SampledHeptaCore(2, depth=2, mode=mode)
            before = torch.random.get_rng_state().clone()
            with torch.no_grad(), patch(
                    __package__ + ".sampled_hepta_core_v3.sample_interval",
                    side_effect=AssertionError("training operator used during deployment")):
                output, state, aux = core(x, .5, generator=torch.Generator().manual_seed(7))
                replay = [[{name: row[name].clone() for name in ("gaussian", "uniform")}
                           for row in step] for step in aux["trace"]]
                other, other_state, other_aux = core(x, .5, innovations=replay)
            self.assertTrue(torch.equal(output, other))
            self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
            self.assertIsNone(aux["kernel_log_mass"]); self.assertIsNone(other_aux["kernel_log_mass"])
            for a, b in zip(state, other_state, strict=True):
                for name in a:
                    self.assertTrue(torch.equal(a[name], b[name]))
            for step in aux["trace"]:
                for row in step:
                    self.assertFalse(row["training_gradient_representation_available"])
                    self.assertIsNone(row["observed_global_hit_log_mass"])
                    self.assertTrue(bool((row["transport_method"] == -1).all()))

    def test_forward_domain_failures_are_not_resampled_or_repaired(self):
        z, u = torch.tensor(0., dtype=torch.float64), torch.tensor(.5, dtype=torch.float64)
        with self.assertRaisesRegex(ValueError, "no_grad"):
            sample_interval_forward(*self.inputs(), gaussian=z, uniform=u)
        with torch.no_grad():
            with self.assertRaises(ValueError):
                sample_interval_forward(*self.inputs(), gaussian=z, uniform=u + .5)
            with self.assertRaises(ValueError):
                sample_interval_forward(*self.inputs(), gaussian=z.float(), uniform=u)
            with self.assertRaises(FloatingPointError):
                sample_interval_forward(*self.inputs(sigma=1e200), gaussian=z, uniform=u)


if __name__ == "__main__":
    unittest.main()
