"""Torch finite-law gradients and real four-file sampled learning integration."""

from dataclasses import replace
from itertools import product
import math
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .contract import digest
from .mechanism_data import batch
from .model import tensor_digest
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_learning_v3 import (
    UnsupportedSampledLoss, _anchor_surrogate, _score_surrogate,
    _text_pattern_expectation, _text_rb_surrogate, sampled_service_loss,
)
from .sampled_model_v3 import SampledJointGeneratorV3
from .sampled_replay_v3 import replay_sampled
from .sampled_runtime_v3 import execute_sampled
from .sampled_training_estimators_v3 import quantized_media_text_rb


def torch_finite_objectives(theta):
    """512 prefix/Gaussian-bin/two-text atoms with live shared-parameter graphs.

    The Gaussian bin probability is analytic. It verifies gradient means,
    not variance of an actual per-realization Gaussian score.
    """
    zero = theta * 0
    objective, score, rb, anchor_objective, anchor_score, wrong_anchor = [zero] * 6
    baseline = theta.new_tensor(.17)
    bernoulli = lambda event, probability: probability if event else 1 - probability
    for a0, h1, e1, a1, h2, e2, media_bit, text1, text2 in product((0, 1), repeat=9):
        pa0 = torch.sigmoid(.7 * theta - .1)
        ph1 = torch.sigmoid(1.1 * theta + .3 * a0 - .2)
        v1 = -.2 * theta if h1 else .8 * theta + .25 * a0 + .3 * (2 * e1 - 1)
        pa1 = torch.sigmoid(-.4 * theta + .6 * v1 + .1)
        ph2 = torch.sigmoid(.5 * theta + .7 * v1 - .2 * a1)
        v2 = .1 * theta if h2 else .65 * v1 + .45 * theta + .2 * a1 + .25 * (2 * e2 - 1)
        p1 = torch.sigmoid(.9 * theta + 1.2 * v2 - .1 * a0 + .15 * a1)
        p2 = torch.sigmoid(-.35 * theta + .4 * v1 + .8 * v2 - .2 * a1)
        pm = .5 * torch.special.erfc(-(.3 * theta + .5 * v2 - .1 * a0) / (.7 * math.sqrt(2)))
        action = bernoulli(a0, pa0).log() + bernoulli(a1, pa1).log()
        kernel = bernoulli(h1, ph1).log() + bernoulli(h2, ph2).log()
        media = bernoulli(media_bit, pm).log()
        text = bernoulli(text1, p1).log() + bernoulli(text2, p2).log()
        mass = .25 * torch.exp(action + kernel + media + text)
        service = .02 + .03 * a0 + .04 * a1
        risk = theta.new_tensor(math.expm1(-2 * (.4 * media_bit + .175 * (text1 + text2) - service)) / 2)
        constants = [theta.new_tensor(math.expm1(-2 * (.4 * media_bit + .175 * (c1 + c2) - service)) / 2)
                     for c1, c2 in ((0, 0), (0, 1), (1, 0), (1, 1))]
        conditional = _text_pattern_expectation((p1, p2), constants)
        anchor = (v2 - .4).square() + .15 * theta.square() + .05 * v1.square()
        objective = objective + mass * risk
        score = score + mass.detach() * _score_surrogate(risk, action, kernel, media, text, baseline)
        rb = rb + mass.detach() * _text_rb_surrogate(conditional, action, kernel, media, baseline)
        anchor_objective = anchor_objective + mass * anchor
        anchor_score = anchor_score + mass.detach() * _anchor_surrogate(anchor, action, kernel)
        wrong_anchor = wrong_anchor + mass.detach() * _anchor_surrogate(anchor, action, zero)
    return objective, score, rb, anchor_objective, anchor_score, wrong_anchor


class SampledLearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def _episodes(self, *, count=1, three_shared=False):
        torch.manual_seed(7341)
        model = SampledJointGeneratorV3(2, mode="ordinary" if three_shared else "dual")
        history = HistoricalResidualBaseline(strength=1.)
        snapshot = history.begin_update(0, count)
        retained = os.environ.get("HEPTA_QUALIFICATION_OUTPUT_ROOT")
        if retained:
            directory = Path(retained) / ("sampled-learning-" + self._testMethodName)
            directory.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
            directory = Path(temporary.name)
        (directory / "BASELINE.json").write_text(__import__("json").dumps(snapshot.receipt(), sort_keys=True) + "\n")
        torch.save({"config": model.config, "state_dict": model.state_dict()}, directory / "MODEL.pt")
        namespace = "sampled-loss-v3-qualification"
        targets, replays = [], []
        for index in range(count):
            public, target = batch([index + 1], namespace)
            public = {key: value if key == "tokens" else value.double() for key, value in public.items()}
            observer = RestorationObserver(target, namespace=namespace, source_id=index + 1)
            torch.save({"public": public, "target": target}, directory / f"INPUT-{index:03d}.pt")
            destination = directory / f"EPISODE-{index:03d}"
            actions = ("shared", "shared", "shared", "stop") if three_shared else ("shared", "image", "stop")
            with torch.no_grad():
                episode = execute_sampled(model, public, observer, destination, seed=51000 + index,
                    source_id=index + 1, initial_credits=190, horizon=3 if three_shared else 2,
                    strategy="fixed", fixed_actions=actions, resource_observation="logical_zero",
                    learning_baseline=snapshot)
            self.assertIsNone(episode.record["failure"])
            self.assertEqual(set(episode.record["artifact_sha256"]), {"image", "audio", "video", "text"})
            replays.append(replay_sampled(model, public, observer, destination))
            targets.append(target)
        return model, history, snapshot, replays, targets

    def test_torch_shared_parameter_score_and_exact_two_text_rb_match_enumeration(self):
        theta = torch.tensor(.3, dtype=torch.float64, requires_grad=True)
        objective, score, rb, *_ = torch_finite_objectives(theta)
        truth, = torch.autograd.grad(objective, theta, retain_graph=True)
        expected = quantized_media_text_rb(.3)["mean_gradients"]["full_score"]
        self.assertAlmostEqual(float(truth), expected, delta=2e-12)
        for value in (score, rb):
            actual, = torch.autograd.grad(value, theta, retain_graph=True)
            self.assertAlmostEqual(float(actual), float(truth), delta=2e-12)

    def test_torch_anchor_needs_core_event_scores_in_shared_parameter_graph(self):
        theta = torch.tensor(.3, dtype=torch.float64, requires_grad=True)
        _, _, _, objective, correct, wrong = torch_finite_objectives(theta)
        truth, = torch.autograd.grad(objective, theta, retain_graph=True)
        actual, = torch.autograd.grad(correct, theta, retain_graph=True)
        omitted, = torch.autograd.grad(wrong, theta)
        self.assertAlmostEqual(float(actual), float(truth), delta=2e-12)
        self.assertGreater(abs(float(omitted - truth)), .001)

    def test_real_two_episode_score_rb_anchor_preserve_actual_returns_and_commit_after_update(self):
        model, history, snapshot, replays, targets = self._episodes(count=2)
        record_hashes = [digest(replay.record) for replay in replays]
        score_loss, score_stats, _ = sampled_service_loss(model, replays, targets, snapshot, estimator="score")
        gradients = torch.autograd.grad(score_loss, tuple(model.parameters()), retain_graph=True, allow_unused=True)
        self.assertTrue(all(value is None or bool(torch.isfinite(value).all()) for value in gradients))
        self.assertGreater(sum(float(value.abs().sum()) for value in gradients if value is not None), 0.)
        loss, stats, values = sampled_service_loss(model, replays, targets, snapshot, estimator="text_rb", anchor_weight=.05)
        self.assertEqual(stats["score_population"]["terminal_text_scores"], 0)
        self.assertEqual(score_stats["score_population"]["terminal_text_scores"], 2)
        self.assertEqual(stats["score_population"]["kernel_layers"], 4)
        self.assertGreater(stats["mean_actual_anchor_objective"], 0.)
        self.assertEqual(len(values), snapshot.expected_episodes)
        self.assertEqual(history.state()["completed_episodes"], 0)
        self.assertEqual(record_hashes, [digest(replay.record) for replay in replays])
        self.assertEqual(stats["actual_full_net_returns_unchanged"], [r.record["net_return"] for r in replays])
        original = tensor_digest(model.state_dict())
        optimizer = torch.optim.SGD(model.parameters(), lr=1e-5)
        optimizer.zero_grad(); loss.backward(); optimizer.step()
        self.assertNotEqual(original, tensor_digest(model.state_dict()))
        history.commit(snapshot, values)
        self.assertEqual(history.state()["completed_episodes"], 2)

    def test_registered_four_pattern_rb_uses_observer_constants_and_keeps_target_detached(self):
        model, _, snapshot, replays, targets = self._episodes()
        _, stats, values = sampled_service_loss(model, replays, targets, snapshot, estimator="text_rb")
        row, target = replays[0], targets[0]
        probabilities = [float(logits.softmax(-1).gather(1, target["text"][:, i:i + 1]).detach())
                         for i, logits in enumerate(model.outputs(row.terminal_state)["text"])]
        first, second = probabilities
        weights = ((1-first)*(1-second), (1-first)*second, first*(1-second), first*second)
        risks = [math.expm1(-2*(utility-row.record["service_cost"]))/2
                 for utility in stats["offline_counterfactual_utility_constants"][0]]
        self.assertAlmostEqual(values[0], math.fsum(w*h for w,h in zip(weights,risks)), places=14)
        self.assertEqual(stats["counterfactual_files_written"], 0)
        self.assertFalse(stats["actual_full_net_replaced"])
        self.assertTrue(all(value.grad is None for value in target.values()))

    def test_integer_ledger_accepts_the_three_shared_one_ulp_rounding_path(self):
        model, _, snapshot, replays, targets = self._episodes(three_shared=True)
        record = replays[0].record
        self.assertEqual(record["budget"]["spent_service_credits"], 185)
        self.assertNotEqual(record["service_cost"], math.fsum(event["service_cost"] for event in record["events"]))
        loss, stats, _ = sampled_service_loss(model, replays, targets, snapshot, estimator="text_rb")
        self.assertTrue(torch.isfinite(loss))
        self.assertEqual(stats["score_population"]["kernel_layers"], 3)

    def test_missing_duplicated_or_failed_row_rejects_whole_batch(self):
        model, history, snapshot, replays, targets = self._episodes(count=2)
        original = tensor_digest(model.state_dict())
        with self.assertRaisesRegex(UnsupportedSampledLoss, "complete declared batch"):
            sampled_service_loss(model, replays[:1], targets[:1], snapshot)
        with self.assertRaisesRegex(UnsupportedSampledLoss, "duplicated"):
            sampled_service_loss(model, [replays[0], replays[0]], [targets[0], targets[0]], snapshot)
        bad = replace(replays[1], record={**replays[1].record, "failure": "unsupported_late_failure"})
        with self.assertRaisesRegex(UnsupportedSampledLoss, "entire batch"):
            sampled_service_loss(model, [replays[0], bad], targets, snapshot, estimator="text_rb")
        self.assertEqual(original, tensor_digest(model.state_dict()))
        self.assertEqual(history.state()["completed_updates"], 0)

    def test_wrong_target_current_batch_baseline_and_measured_clock_profile_are_rejected(self):
        model, _, snapshot, replays, targets = self._episodes()
        wrong = {name: value.clone() for name, value in targets[0].items()}
        wrong["image"][0,0,0,0] = .123
        with self.assertRaisesRegex(UnsupportedSampledLoss, "target hash"):
            sampled_service_loss(model, replays, [wrong], snapshot)
        with self.assertRaisesRegex(UnsupportedSampledLoss, "first update"):
            sampled_service_loss(model, replays, targets, replace(snapshot, mean=.2))
        forged = replace(snapshot, update=1, prior_updates=1, prior_episodes=1,
                         mean=math.expm1(-2*replays[0].record["service_only_return"])/2)
        with self.assertRaisesRegex(UnsupportedSampledLoss, "frozen before"):
            sampled_service_loss(model, replays, targets, forged)
        bad_record = {**replays[0].record, "profile": {**replays[0].record["profile"], "resource_observation": "measured"}}
        with self.assertRaisesRegex(UnsupportedSampledLoss, "logical clocks"):
            sampled_service_loss(model, [replace(replays[0], record=bad_record)], targets, snapshot)


if __name__ == "__main__":
    unittest.main()
