"""Four integration gates added to the unchanged 52 temporal component tests."""

import unittest

import torch

from . import sampled_hepta_core_v3
from . import sampled_hepta_torch_logmass_v4 as new_kernel
from . import sampled_hepta_torch_v3 as old_kernel
from .conditional_mechanism_v4 import source, tensor_task
from .model import tensor_digest
from .sampled_execution_contract_v3 import model_execution_snapshot
from .sampled_model_v3 import SampledJointGeneratorV3


def parameters(rows):
    return tuple(torch.tensor(value, dtype=torch.float64, requires_grad=True)
                 for value in rows)


class TemporalLogmassIntegrationTests(unittest.TestCase):
    def test_original_small_hit_complement_failure_now_has_complete_score(self):
        values = (-2.8548556986353586, 1.0638416021526864,
                  0.19758180214245502, 0.633633854341468, 0.5, 0.0)
        gaussian = torch.tensor(0.1, dtype=torch.float64)
        uniform = torch.tensor(0.5, dtype=torch.float64)
        with self.assertRaises(FloatingPointError):
            old_kernel.sample_interval(*parameters(values), gaussian=gaussian, uniform=uniform)
        inputs = parameters(values)
        sample = new_kernel.sample_interval(*inputs, gaussian=gaussian, uniform=uniform)
        self.assertFalse(bool(sample.hit))
        self.assertEqual(float(sample.survival_probability), 1.0)
        self.assertGreater(float(sample.hit_probability), 0.0)
        self.assertLessEqual(float(sample.hit_probability), new_kernel.RARE_HIT_MAXIMUM)
        self.assertLess(float(sample.log_hit_mass.detach()), 0.0)
        score = torch.autograd.grad(sample.log_hit_mass, inputs, retain_graph=True)
        transport = torch.autograd.grad(sample.voltage, inputs)
        self.assertTrue(all(bool(torch.isfinite(value).all()) for value in (*score, *transport)))
        self.assertTrue(all(float(value) != 0.0 for value in score[:5]))
        self.assertEqual(float(score[5]), 0.0)

    def test_original_accepted_hit_and_survivor_values_gradients_stay_exact(self):
        rows = ([0.1, 0.1], [0.9, 0.9], [0.2, 0.2],
                [0.7, 0.7], [0.5, 0.5], [-0.2, -0.2])
        gaussian = torch.tensor([-0.3, 2.0], dtype=torch.float64)
        uniform = torch.tensor([0.9, 0.1], dtype=torch.float64)
        old_inputs, new_inputs = parameters(rows), parameters(rows)
        old = old_kernel.sample_interval(*old_inputs, gaussian=gaussian, uniform=uniform)
        new = new_kernel.sample_interval(*new_inputs, gaussian=gaussian, uniform=uniform)
        self.assertEqual(old.hit.tolist(), [False, True])
        for field in ("voltage", "log_hit_mass", "hit", "unreset_endpoint",
                      "conditional_bridge_probability", "transport_analytic_error",
                      "transport_method", "hit_probability", "survival_probability"):
            self.assertTrue(torch.equal(getattr(old, field), getattr(new, field)), field)
        old_grad = torch.autograd.grad(old.voltage.square().sum() + old.log_hit_mass.sum(), old_inputs)
        new_grad = torch.autograd.grad(new.voltage.square().sum() + new.log_hit_mass.sum(), new_inputs)
        self.assertTrue(all(torch.equal(left, right)
                            for left, right in zip(old_grad, new_grad, strict=True)))

    def test_actual_generator_uses_versioned_kernel_and_same_forward_law(self):
        self.assertIs(sampled_hepta_core_v3.sample_interval, new_kernel.sample_interval)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(20261208077)
            model = SampledJointGeneratorV3(width=4, depth=1, mode="dual",
                                           observation="full_public", controller_width=4)
        before = model_execution_snapshot(model)
        self.assertIn("sampled_hepta_torch_logmass_v4.py", before["source_sha256"])
        self.assertIn("log-complement", before["config"]["core_profile"])
        observation, _ = source(5, "hepta-logmass-integrated-qualification-v2")
        public, _ = tensor_task(observation, 15)
        def advance():
            rng = torch.Generator(device="cpu").manual_seed(2026120881)
            state = model.encode(public)
            for _ in range(3):
                state, _ = model.advance(state, "shared", public, core_generator=rng)
            return state, rng
        with torch.enable_grad():
            training, training_rng = advance()
        with torch.no_grad():
            inference, inference_rng = advance()
        self.assertEqual(tensor_digest(training.tensors()), tensor_digest(inference.tensors()))
        self.assertEqual(tensor_digest(model.outputs(training)), tensor_digest(model.outputs(inference)))
        self.assertTrue(torch.equal(training_rng.get_state(), inference_rng.get_state()))
        self.assertEqual(before, model_execution_snapshot(model))

    def test_unqualified_underflow_and_high_hit_domains_still_reject(self):
        gaussian = torch.tensor(0.0, dtype=torch.float64)
        uniform = torch.tensor(0.5, dtype=torch.float64)
        for values in ((-40.0, 1.0, 0.0, 1.0, 1.0, 0.0),
                       (0.0, 1.0, 100.0, 1.0, 1.0, 0.0)):
            for kernel in (old_kernel, new_kernel):
                with self.assertRaises(FloatingPointError):
                    kernel.sample_interval(*parameters(values), gaussian=gaussian, uniform=uniform)
        self.assertFalse(gaussian.requires_grad)
        self.assertFalse(uniform.requires_grad)

