"""Exact finite mixed-law gradients and real Hepta observable particles."""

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
from .joint_kernel_v4 import kernel
from .kernel_score_torch_v4 import fixed_schedule_kernel_score, text_rb_surrogate, text_rb_terms
from .model import tensor_digest
from .observable_codec_v3 import write_observation
from .sampled_model_v3 import SampledJointGeneratorV3


def _binary_observation(bit, text=(0, 0)):
    return {"image": np.full((3, 16, 16), bit * 255, dtype=np.uint8),
            "audio": np.zeros(1024, dtype=np.int16), "video": np.zeros((4, 3, 16, 16), dtype=np.uint8),
            "text": np.array(text, dtype=np.int64)}


def _law(theta, hit):
    media = (.2 + .4 * theta + (.3 if hit else -.2)).sigmoid()
    first = (-.1 + .3 * theta + .2 * hit).sigmoid()
    second = (.15 - .2 * theta + .1 * hit).sigmoid()
    heads = tuple(torch.cat((torch.stack((1 - p, p)), theta.new_zeros(count - 2)))
                  for p, count in ((first, 63), (second, 17)))
    return media, heads


def _fixture():
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(2026120720)
        model = SampledJointGeneratorV3(width=4, depth=1, mode="dual", observation="full_public", controller_width=4)
    model.eval()
    observation, _ = source(2, "kernel-score-v4-qualification")
    public, _ = tensor_task(observation, 1)
    return model, public, observation


class KernelScoreTorchTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_KERNEL_SCORE_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = Path(retained) / self._testMethodName if retained else Path(self.temporary.name)
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def test_text_RB_matches_complete_two_head_label_enumeration(self):
        theta = torch.tensor(.37, dtype=torch.float64, requires_grad=True)
        observations = [_binary_observation(0), _binary_observation(1)]
        probabilities = [_law(theta, hit)[1] for hit in (0, 1)]
        target = _binary_observation(1, (1, 0))
        result = text_rb_terms(observations, probabilities, target)
        exact_targets, exact_pairs = [], []
        for i in range(2):
            terms = []
            for a, b in itertools.product((0, 1), repeat=2):
                value = _binary_observation(i, (a, b))
                terms.append(probabilities[i][0][a] * probabilities[i][1][b] * kernel(value, target))
            exact_targets.append(torch.stack(terms).sum())
        for a, b, c, d in itertools.product((0, 1), repeat=4):
            mass = probabilities[0][0][a] * probabilities[0][1][b] * probabilities[1][0][c] * probabilities[1][1][d]
            exact_pairs.append(mass * kernel(_binary_observation(0, (a, b)), _binary_observation(1, (c, d))))
        exact = sum(exact_targets) - torch.stack(exact_pairs).sum()
        self.assertAlmostEqual(float(result["objective"].detach()), float(exact.detach()), places=14)
        first, = torch.autograd.grad(result["objective"], theta, retain_graph=True)
        second, = torch.autograd.grad(exact, theta)
        self.assertAlmostEqual(float(first), float(second), places=14)

    def test_complete_mixed_surrogate_matches_exact_finite_model_gradient(self):
        target = _binary_observation(1, (1, 0))
        theta_value = .27
        theta = torch.tensor(theta_value, dtype=torch.float64, requires_grad=True)
        hprob = theta.sigmoid()
        values = [_binary_observation(bit, (a, b)) for bit, a, b in itertools.product((0, 1), repeat=3)]
        masses = []
        for bit, a, b in itertools.product((0, 1), repeat=3):
            terms = []
            for hit in (0, 1):
                media, heads = _law(theta, hit)
                terms.append((hprob if hit else 1 - hprob) * (media if bit else 1 - media) * heads[0][a] * heads[1][b])
            masses.append(torch.stack(terms).sum())
        exact = 2 * sum(p * kernel(value, target) for p, value in zip(masses, values, strict=True))
        exact = exact - sum(masses[i] * masses[j] * kernel(values[i], values[j]) for i in range(8) for j in range(8))
        expected, = torch.autograd.grad(exact, theta)
        gradients, objectives, path_only = [], [], []
        for particles in itertools.product(tuple(itertools.product((0, 1), repeat=2)), repeat=2):
            theta = torch.tensor(theta_value, dtype=torch.float64, requires_grad=True)
            hprob = theta.sigmoid()
            logs, observations, heads, mass = [], [], [], theta.new_ones(())
            for hit, bit in particles:
                media, text = _law(theta, hit)
                probability = (hprob if hit else 1 - hprob) * (media if bit else 1 - media)
                mass = mass * probability
                logs.append(probability.log()); observations.append(_binary_observation(bit)); heads.append(text)
            result = text_rb_surrogate(observations, heads, target, torch.stack(logs))
            gradient, = torch.autograd.grad(result["surrogate"], theta, retain_graph=True)
            direct, = torch.autograd.grad(result["objective"], theta)
            weight = float(mass.detach())
            gradients.append(weight * float(gradient)); path_only.append(weight * float(direct))
            objectives.append(weight * float(result["objective"].detach()))
        self.assertAlmostEqual(math.fsum(gradients), float(expected), places=13)
        self.assertAlmostEqual(math.fsum(objectives), float(exact.detach()), places=13)
        self.assertGreater(abs(math.fsum(path_only) - float(expected)), 1e-6)

    def test_real_hepta_graph_and_actual_codec_files(self):
        model, public, target = _fixture()
        result = fixed_schedule_kernel_score(model, public, target, core_seeds=(31, 37, 41),
            emission_seeds=(43, 47, 53), schedule=("shared", "verify", "audio"))
        named = list(model.named_parameters())
        gradients = torch.autograd.grad(result["surrogate"], [p for _, p in named], allow_unused=True)
        self.assertTrue(all(bool(torch.isfinite(g).all()) for g in gradients if g is not None))
        for prefix in ("core.", "emissions."):
            self.assertTrue(any(name.startswith(prefix) and g is not None and bool((g != 0.).any())
                                for (name, _), g in zip(named, gradients, strict=True)))
        _, target_hashes = write_observation(target, self.root / "target")
        delivered = []
        for index, observation in enumerate(result["observations"]):
            readback, hashes = write_observation(observation, self.root / f"particle-{index}")
            self.assertEqual(array_identity(readback), result["receipt"]["particles"][index]["observation_sha256"])
            delivered.append(hashes)
        receipt = {**result["receipt"], "target_hashes": target_hashes, "delivered_hashes": delivered,
            "actual_media_files": 16, "kernel_score": float(result["objective"].detach()),
            "gradient_sha256": tensor_digest({n: g for (n, _), g in zip(named, gradients, strict=True) if g is not None})}
        (self.root / "ACTUAL_KERNEL_SCORE.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")

    def test_private_target_changes_neither_particles_nor_rng(self):
        model, public, target = _fixture()
        changed = {k: v.copy() for k, v in target.items()}
        changed["audio"] *= -1; changed["text"][:] = [62, 16]
        args = {"core_seeds": (61, 67), "emission_seeds": (71, 73), "schedule": ("shared",)}
        before = torch.random.get_rng_state().clone()
        first = fixed_schedule_kernel_score(model, public, target, **args)
        second = fixed_schedule_kernel_score(model, public, changed, **args)
        self.assertEqual(first["receipt"]["particles"], second["receipt"]["particles"])
        self.assertEqual([array_identity(x) for x in first["observations"]], [array_identity(x) for x in second["observations"]])
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        self.assertNotEqual(float(first["objective"].detach()), float(second["objective"].detach()))

    def test_text_samples_are_integrated_and_duplicate_outputs_not_filtered(self):
        theta = torch.tensor(.1, dtype=torch.float64, requires_grad=True)
        pair = _law(theta, 1)[1]
        target = _binary_observation(1)
        first = text_rb_terms([target, target], [pair, pair], target)
        changed = _binary_observation(1, (62, 16))
        second = text_rb_terms([changed, target], [pair, pair], target)
        self.assertTrue(torch.equal(first["objective"], second["objective"]))
        self.assertGreater(float(first["offdiagonal_pair_expectations"][0, 1].detach()), 0.)

    def test_invalid_streams_probability_and_score_contracts_are_rejected(self):
        model, public, target = _fixture()
        with self.assertRaises(ValueError):
            fixed_schedule_kernel_score(model, public, target, core_seeds=(1, 2), emission_seeds=(2, 3), schedule=("shared",))
        with self.assertRaises(ValueError):
            fixed_schedule_kernel_score(model, public, target, core_seeds=(1, 2), emission_seeds=(3, 4), schedule=("stop",))
        theta = torch.tensor(.1, dtype=torch.float64)
        pair = _law(theta, 0)[1]
        with self.assertRaises(ValueError):
            text_rb_terms([target, target], [(pair[0][:4], pair[1]), pair], target)
        with self.assertRaises(ValueError):
            text_rb_surrogate([target, target], [pair, pair], target, torch.ones(2, dtype=torch.float64))


if __name__ == "__main__":
    unittest.main()
