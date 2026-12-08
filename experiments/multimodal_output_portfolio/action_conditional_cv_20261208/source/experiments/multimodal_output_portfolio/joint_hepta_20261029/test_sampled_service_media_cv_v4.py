"""Analytic first-order identity and actual four-modal replay qualification."""

from dataclasses import replace
import math
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .mechanism_data import batch
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_learning_v3 import UnsupportedSampledLoss, sampled_service_loss
from .sampled_model_v3 import SampledJointGeneratorV3
from .sampled_replay_v3 import replay_sampled
from .sampled_runtime_v3 import execute_sampled
from .sampled_service_media_cv_v4 import media_cv_surrogate, sampled_service_cv_loss


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    exponential = math.exp(value)
    return exponential / (1 + exponential)


def scalar_risk_and_derivatives(theta, h, q):
    p1, p2 = (
        sigmoid(0.3 * theta + 0.2 * h - 0.1),
        sigmoid(-0.25 * theta + 0.5 * h + 0.2),
    )
    dp1, dp2 = 0.3 * p1 * (1 - p1), -0.25 * p2 * (1 - p2)
    media = 0.65 * math.exp(-4 * (q - 0.7) ** 2)
    cost = 0.01 + 0.02 * h
    returns = [media + 0.175 * count - cost for count in (0, 1, 1, 2)]
    f = [math.expm1(-2 * value) / 2 for value in returns]
    weights = ((1 - p1) * (1 - p2), (1 - p1) * p2, p1 * (1 - p2), p1 * p2)
    value = math.fsum(weight * entry for weight, entry in zip(weights, f, strict=True))
    direct = dp1 * ((1 - p2) * (f[2] - f[0]) + p2 * (f[3] - f[1]))
    direct += dp2 * ((1 - p1) * (f[1] - f[0]) + p1 * (f[3] - f[2]))
    derivative_q = math.fsum(
        -weight * math.exp(-2 * ret)
        for weight, ret in zip(weights, returns, strict=True)
    )
    derivative_q *= media * (-8 * (q - 0.7))
    return value, direct, derivative_q


class MediaControlVariateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_shared_parameter_derivative_matches_independent_scalar_formula(self):
        for parameter in (-1.0, 0.3, 1.0):
            for h, y in ((0, -0.7), (0, 0.4), (1, -0.2), (1, 1.3)):
                theta = torch.tensor(parameter, dtype=torch.float64, requires_grad=True)
                mu = 0.4 * theta + 0.25 * h
                fixed_y = theta.new_tensor(y)
                linked_y = mu + (fixed_y - mu).detach()
                prefix_probability = torch.sigmoid(0.7 * theta - 0.2)
                prefix = (prefix_probability if h else 1 - prefix_probability).log()
                media_score = -0.5 * ((fixed_y - mu) / 0.7).square() - math.log(
                    0.7 * math.sqrt(2 * math.pi)
                )
                p1, p2 = (
                    torch.sigmoid(0.3 * theta + 0.2 * h - 0.1),
                    torch.sigmoid(-0.25 * theta + 0.5 * h + 0.2),
                )
                weights = ((1 - p1) * (1 - p2), (1 - p1) * p2, p1 * (1 - p2), p1 * p2)

                def risk(q):
                    quality = 0.65 * torch.exp(-4 * (q - 0.7).square())
                    return sum(
                        weight
                        * torch.expm1(-2 * (quality + 0.175 * count - 0.01 - 0.02 * h))
                        / 2
                        for weight, count in zip(weights, (0, 1, 1, 2), strict=True)
                    )

                q = round(sigmoid(y) * 4) / 4
                canonical = risk(theta.new_tensor(q))
                fixed, linked = (
                    risk(torch.sigmoid(fixed_y)),
                    risk(torch.sigmoid(linked_y)),
                )
                baseline = theta.new_tensor(-0.33)
                surrogate = media_cv_surrogate(
                    canonical,
                    prefix,
                    theta * 0,
                    media_score,
                    baseline,
                    fixed,
                    linked,
                    1.0,
                )
                (actual,) = torch.autograd.grad(surrogate, theta)
                f, direct, _ = scalar_risk_and_derivatives(parameter, h, q)
                continuous_q = sigmoid(y)
                proxy, _, proxy_q = scalar_risk_and_derivatives(
                    parameter, h, continuous_q
                )
                prefix_derivative = 0.7 * (h - sigmoid(0.7 * parameter - 0.2))
                emission_derivative = 0.4 * (y - (0.4 * parameter + 0.25 * h)) / 0.7**2
                expected = (
                    direct
                    + (f + 0.33) * prefix_derivative
                    + (f - proxy) * emission_derivative
                )
                expected += 0.4 * proxy_q * continuous_q * (1 - continuous_q)
                self.assertAlmostEqual(float(actual), expected, delta=2e-12)

    def _actual(self):
        torch.manual_seed(2026120804)
        model = SampledJointGeneratorV3(2, mode="dual")
        history = HistoricalResidualBaseline(strength=1.0)
        baseline = history.begin_update(0, 2)
        retained = os.environ.get("HEPTA_MEDIA_CV_QUALIFICATION_ROOT")
        if retained:
            root = Path(retained) / self._testMethodName
            root.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            root = Path(temporary.name)
        replays, targets = [], []
        namespace = "ndu-media-cv-v4-qualification-only-20261208"
        for index, schedule in enumerate(
            (("shared", "stop"), ("shared", "shared", "shared", "stop"))
        ):
            public, target = batch([index + 1], namespace)
            public = {
                key: value if key == "tokens" else value.double()
                for key, value in public.items()
            }
            observer = RestorationObserver(
                target, namespace=namespace, source_id=index + 1
            )
            destination = root / f"episode-{index:02d}"
            with torch.no_grad():
                actual = execute_sampled(
                    model,
                    public,
                    observer,
                    destination,
                    seed=202612080040 + index,
                    source_id=index + 1,
                    initial_credits=190,
                    horizon=3,
                    strategy="fixed",
                    fixed_actions=schedule,
                    resource_observation="logical_zero",
                    learning_baseline=baseline,
                )
            self.assertIsNone(actual.record["failure"])
            self.assertEqual(
                set(actual.record["artifact_sha256"]),
                {"image", "audio", "video", "text"},
            )
            replays.append(replay_sampled(model, public, observer, destination))
            targets.append(target)
        return model, baseline, replays, targets

    def test_zero_coefficient_returns_original_reference_and_gradient(self):
        model, baseline, replays, targets = self._actual()
        original, _, values = sampled_service_loss(
            model, replays, targets, baseline, estimator="text_rb"
        )
        alternative, statistics, recovered = sampled_service_cv_loss(
            model, replays, targets, baseline, coefficient=0.0
        )
        self.assertEqual(values, recovered)
        self.assertEqual(statistics["new_scientific_episodes"], 0)
        parameters = [value for value in model.parameters() if value.requires_grad]
        left = torch.autograd.grad(
            original, parameters, allow_unused=True, retain_graph=True
        )
        right = torch.autograd.grad(alternative, parameters, allow_unused=True)
        for a, b in zip(left, right, strict=True):
            self.assertEqual(a is None, b is None)
            if a is not None:
                self.assertTrue(torch.equal(a, b))

    def test_actual_full_media_replay_preserves_canonical_risk_and_model(self):
        model, baseline, replays, targets = self._actual()
        before = tensor_digest(model.state_dict())
        _, _, values = sampled_service_loss(
            model, replays, targets, baseline, estimator="text_rb"
        )
        loss, statistics, recovered = sampled_service_cv_loss(
            model, replays, targets, baseline
        )
        self.assertEqual(values, recovered)
        parameters = [value for value in model.parameters() if value.requires_grad]
        gradients = torch.autograd.grad(loss, parameters, allow_unused=True)
        self.assertTrue(
            all(
                value is None or bool(torch.isfinite(value).all())
                for value in gradients
            )
        )
        self.assertTrue(
            any(value is not None and bool((value != 0).any()) for value in gradients)
        )
        self.assertEqual(tensor_digest(model.state_dict()), before)
        self.assertEqual(statistics["counterfactual_files_written"], 0)
        self.assertTrue(statistics["proxy_is_not_substituted_for_actual_objective"])
        self.assertTrue(all(parameter.grad is None for parameter in model.parameters()))

    def test_changed_owned_emission_identity_rejects_whole_batch(self):
        model, baseline, replays, targets = self._actual()
        bad = dict(replays[0].record)
        bad["emitted_sample_sha256"] = "0" * 64
        mutated = [replace(replays[0], record=bad), replays[1]]
        with self.assertRaises(UnsupportedSampledLoss):
            sampled_service_cv_loss(model, mutated, targets, baseline)

    def test_nonfinite_coefficient_is_not_admitted(self):
        with self.assertRaises(ValueError):
            media_cv_surrogate(None, None, None, None, None, None, None, float("nan"))


if __name__ == "__main__":
    unittest.main()
