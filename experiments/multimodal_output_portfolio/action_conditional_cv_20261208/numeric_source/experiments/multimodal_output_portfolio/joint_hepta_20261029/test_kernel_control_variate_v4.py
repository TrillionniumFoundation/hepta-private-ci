"""Emission parity, Gaussian integration identity and actual mixed CV graphs."""

import itertools
import json
import math
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
import torch

from .conditional_mechanism_v4 import array_identity, source, tensor_task
from .kernel_control_variate_v4 import (
    control_variate_surrogate, fixed_schedule_kernel_control_variate,
    independent_hit_baselines, registered_emission_particle,
)
from .kernel_score_torch_v4 import fixed_schedule_kernel_score
from .model import tensor_digest
from .observable_codec_v3 import write_observation
from .sampled_model_v3 import SampledJointGeneratorV3


def _fixture():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(2026120721)
        model = SampledJointGeneratorV3(width=4, depth=1, mode="dual", observation="full_public", controller_width=4)
    model.eval()
    observation, _ = source(5, "kernel-cv-v4-qualification")
    public, _ = tensor_task(observation, 4)
    return model, public, observation


def _toy_terms(values, probability):
    bandwidth, target = .3, .6
    c = math.exp(-1 / (2 * bandwidth ** 2))
    a = torch.stack([torch.exp(-(value - target).square() / (2 * bandwidth ** 2))
                     * (c + (1 - c) * probability) for value in values])
    b = torch.exp(-(values[0] - values[1]).square() / (2 * bandwidth ** 2))
    b = b * (c + (1 - c) * (probability.square() + (1 - probability).square()))
    pairs = torch.stack((torch.stack((b.new_zeros(()), b)), torch.stack((b, b.new_zeros(())))))
    return {"objective": a.sum() - b, "target_expectations": a,
            "offdiagonal_pair_expectations": pairs, "score_coefficients": a - b}


class KernelControlVariateTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_KERNEL_CV_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = Path(retained) / self._testMethodName if retained else Path(self.temporary.name)
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def test_raw_augmentation_preserves_every_existing_emission_draw_and_rng(self):
        model, public, _ = _fixture()
        state = model.encode(public)
        state, _ = model.advance(state, "shared", public, core_generator=torch.Generator().manual_seed(401))
        first_rng, second_rng = torch.Generator().manual_seed(409), torch.Generator().manual_seed(409)
        sampled, pathwise, full_score = model.sample(state, first_rng)
        actual = registered_emission_particle(model.outputs(state), second_rng)
        for name in sampled:
            self.assertTrue(torch.equal(sampled[name], actual["sampled"][name]))
        for name in ("image", "audio", "video"):
            self.assertTrue(torch.equal(pathwise[name][0], actual["pathwise_continuous_media"][name]))
        self.assertTrue(torch.equal(full_score[0], actual["full_raw_log_probability"]))
        self.assertTrue(torch.equal(first_rng.get_state(), second_rng.get_state()))

    def test_raw_Gaussian_CV_has_zero_expected_derivative_with_shared_text_parameters(self):
        # Smooth two-dimensional Gaussian integrals only. No quadrature of a
        # discontinuous quantizer is used to claim exact canonical gradients.
        nodes, weights = np.polynomial.hermite.hermgauss(16)
        weights = weights / math.sqrt(math.pi)
        records = []
        for theta_value in (-.2, .3):
            estimates = []
            for i, j in itertools.product(range(len(nodes)), repeat=2):
                theta = torch.tensor(theta_value, dtype=torch.float64, requires_grad=True)
                means = (.1 * theta - .01, .1 * theta + .01)
                live = [mean + .035 * math.sqrt(2) * float(nodes[index]) for mean, index in zip(means, (i, j), strict=True)]
                fixed = [value.detach() for value in live]
                probability = (.2 + .3 * theta).sigmoid()
                proxy_fixed = _toy_terms([value.sigmoid() for value in fixed], probability)
                proxy_path = _toy_terms([value.sigmoid() for value in live], probability)
                canonical = {"objective": theta.new_zeros(()), "target_expectations": theta.new_zeros(2),
                    "offdiagonal_pair_expectations": theta.new_zeros((2, 2)), "score_coefficients": theta.new_zeros(2)}
                gaussian = torch.stack([-.5 * ((value - mean) / .035).square() - math.log(.035 * math.sqrt(2 * math.pi))
                                        for value, mean in zip(fixed, means, strict=True)])
                result = control_variate_surrogate(canonical, proxy_fixed, proxy_path, theta.new_zeros(2), gaussian)
                gradient, = torch.autograd.grad(result["surrogate"], theta)
                estimates.append(float(weights[i] * weights[j]) * float(gradient))
            expected = math.fsum(estimates)
            self.assertAlmostEqual(expected, 0., delta=2e-12)
            records.append({"theta": theta_value, "expected_CV_derivative": expected,
                            "quadrature": "16x16_Gauss_Hermite_smooth_proxy_only", "outward_certified": False})
        (self.root / "GAUSSIAN_IDENTITY.json").write_text(json.dumps(records, indent=2) + "\n")

    def test_hit_baseline_excludes_every_part_of_its_own_particle(self):
        a = torch.tensor([.2, .3, .5, .7], dtype=torch.float64)
        b = torch.outer(a, a); b.fill_diagonal_(0.)
        first = independent_hit_baselines({"target_expectations": a, "offdiagonal_pair_expectations": b})
        for i in range(4):
            changed_a, changed_b = a.clone(), b.clone()
            changed_a[i] = .91; changed_b[i, :] = .81; changed_b[:, i] = .81; changed_b[i, i] = 0.
            other = independent_hit_baselines({"target_expectations": changed_a, "offdiagonal_pair_expectations": changed_b})
            self.assertTrue(torch.equal(first[i], other[i]))
        self.assertFalse(first.requires_grad)

    def test_actual_CV_keeps_the_same_canonical_objective_and_finite_gradients(self):
        model, public, target = _fixture()
        args = {"core_seeds": (421, 431, 433, 439), "emission_seeds": (443, 449, 457, 461),
                "schedule": ("shared", "verify", "video")}
        reference = fixed_schedule_kernel_score(model, public, target, **args)
        actual = fixed_schedule_kernel_control_variate(model, public, target, **args)
        self.assertEqual([array_identity(x) for x in reference["observations"]], [array_identity(x) for x in actual["observations"]])
        self.assertAlmostEqual(float(reference["objective"].detach()), float(actual["objective"].detach()), delta=2e-14)
        named = list(model.named_parameters())
        gradients = torch.autograd.grad(actual["surrogate"], [p for _, p in named], allow_unused=True)
        self.assertTrue(all(bool(torch.isfinite(g).all()) for g in gradients if g is not None))
        for prefix in ("core.", "emissions."):
            self.assertTrue(any(n.startswith(prefix) and g is not None and bool((g != 0.).any())
                                for (n, _), g in zip(named, gradients, strict=True)))
        _, target_hashes = write_observation(target, self.root / "target")
        deliveries = []
        for i, observation in enumerate(actual["observations"]):
            restored, hashes = write_observation(observation, self.root / f"particle-{i}")
            self.assertEqual(array_identity(restored), array_identity(observation)); deliveries.append(hashes)
        receipt = {**actual["receipt"], "target_hashes": target_hashes, "deliveries": deliveries,
            "actual_media_files": 20, "kernel_objective": float(actual["objective"].detach()),
            "raw_proxy_objective": float(actual["raw_proxy_objective"].detach()),
            "media_residual_coefficients": actual["media_residual_coefficients"].tolist(),
            "gradient_sha256": tensor_digest({n: g for (n, _), g in zip(named, gradients, strict=True) if g is not None}),
            "variance_reduction_claimed_from_one_draw": False}
        (self.root / "ACTUAL_KERNEL_CV.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")

    def test_private_target_and_replay_leave_all_owned_streams_unchanged(self):
        model, public, target = _fixture()
        args = {"core_seeds": (463, 467), "emission_seeds": (479, 487), "schedule": ("shared",)}
        ambient = torch.random.get_rng_state().clone()
        first = fixed_schedule_kernel_control_variate(model, public, target, **args)
        replay = fixed_schedule_kernel_control_variate(model, public, target, **args)
        changed = {k: v.copy() for k, v in target.items()}; changed["image"][:] = 255 - changed["image"]
        other = fixed_schedule_kernel_control_variate(model, public, changed, **args)
        self.assertEqual(first["receipt"], replay["receipt"])
        self.assertEqual(first["receipt"]["particles"], other["receipt"]["particles"])
        self.assertTrue(torch.equal(ambient, torch.random.get_rng_state()))
        self.assertTrue(torch.equal(first["surrogate"], replay["surrogate"]))

    def test_invalid_score_precision_streams_and_numerical_domain_are_rejected(self):
        model, public, target = _fixture()
        with self.assertRaises(ValueError):
            fixed_schedule_kernel_control_variate(model, public, target, core_seeds=(1, 2), emission_seeds=(2, 3), schedule=("shared",))
        raw = model.outputs(model.encode(public)); raw["audio"] = raw["audio"] + 33.
        with self.assertRaises(ValueError):
            registered_emission_particle(raw, torch.Generator().manual_seed(491))
        with torch.no_grad(), self.assertRaises(ValueError):
            fixed_schedule_kernel_control_variate(model, public, target, core_seeds=(1, 2), emission_seeds=(3, 4), schedule=("shared",))


if __name__ == "__main__":
    unittest.main()
