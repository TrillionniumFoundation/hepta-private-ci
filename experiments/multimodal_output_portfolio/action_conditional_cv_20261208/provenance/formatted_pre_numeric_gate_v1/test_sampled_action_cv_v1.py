"""Finite categorical and source-population contracts, not new media requests."""

from dataclasses import asdict
import unittest

import torch

from .budget_v3 import ACTIONS
from .model import tensor_digest
from .sampled_action_cv_critic_v1 import (
    ActionValueCritic,
    critic_progress,
    fit_completed_batch,
    freeze_critic,
    make_critic_optimizer,
)
from .sampled_action_cv_loss_v1 import action_delta
from .sampled_action_cv_plan_v1 import (
    ARMS,
    BUDGETS,
    all_runs,
    evaluation_cases,
    model_population,
    update_cases,
)


class ActionCvContracts(unittest.TestCase):
    def test_exact_categorical_score_correction_and_live_feature_gradient(self):
        features = torch.tensor([[0.2, -0.4]], dtype=torch.float64, requires_grad=True)
        matrix = torch.tensor(
            [
                [0.2, -0.1],
                [-0.4, 0.7],
                [0.1, 0.3],
                [0.3, 0.1],
                [-0.2, -0.3],
                [0.4, -0.2],
                [0.8, 0.5],
            ],
            dtype=torch.float64,
            requires_grad=True,
        )
        logits = features @ matrix.T
        legal = torch.tensor([[True, True, False, True, False, True, True]])
        logp = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
        coefficients = logits.new_tensor([0.1, 0.8, -0.2, 1.2, 0.3, -0.7, 0.4])
        c = logits.new_tensor([[0.3, -0.6, 9.0, 0.8, 6.0, -0.2, 0.7]])
        indices = [i for i in range(len(ACTIONS)) if bool(legal[0, i])]
        reference = (logp.exp()[0, indices] * coefficients[indices]).sum()
        corrected, omitted = [], []
        for i in indices:
            delta = action_delta(logp, legal, i, c)
            corrected.append(
                logp.exp()[0, i].detach()
                * (coefficients[i] * logp[0, i] + (delta - delta.detach()))
            )
            omitted.append(
                logp.exp()[0, i].detach() * (coefficients[i] - c[0, i]) * logp[0, i]
            )
        expected = torch.autograd.grad(
            reference, (features, matrix, logits), retain_graph=True
        )
        actual = torch.autograd.grad(
            torch.stack(corrected).sum(), (features, matrix, logits), retain_graph=True
        )
        wrong = torch.autograd.grad(
            torch.stack(omitted).sum(), (features, matrix, logits)
        )
        for left, right in zip(expected, actual, strict=True):
            self.assertTrue(torch.allclose(left, right, atol=2e-14, rtol=2e-14))
        self.assertGreater(float(expected[0].abs().max()), 1e-4)
        self.assertGreater(float((wrong[0] - expected[0]).abs().max()), 1e-4)
        p = logp.exp().detach()[0]
        analytic = p * (coefficients - (p * coefficients).sum())
        self.assertTrue(
            torch.allclose(expected[-1][0], analytic, atol=2e-14, rtol=2e-14)
        )
        detached_law = (
            (features.detach() @ matrix.T).masked_fill(~legal, -torch.inf).softmax(-1)
        )
        detached_loss = (detached_law[0, indices] * coefficients[indices]).sum()
        detached_feature_gradient = torch.autograd.grad(
            detached_loss, features, allow_unused=True
        )[0]
        self.assertIsNone(detached_feature_gradient)
        self.assertGreater(float(expected[0].abs().max()), 1e-4)

    def test_zero_critic_at_arbitrary_past_baseline_consumes_no_rng(self):
        before = tensor_digest(torch.get_rng_state())
        critic = ActionValueCritic()
        features = torch.arange(12120, dtype=torch.float64).reshape(1, -1) / 12120.0
        for baseline in (-7.5, 0.0, 3.25):
            value = critic(features, baseline)
            self.assertEqual(
                tensor_digest(value), tensor_digest(torch.zeros_like(value))
            )
        self.assertEqual(sum(p.numel() for p in critic.parameters()), 84854)
        self.assertEqual(before, tensor_digest(torch.get_rng_state()))

    def test_illegal_entries_are_never_multiplied_by_zero_scores(self):
        logits = torch.tensor(
            [[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]],
            dtype=torch.float64,
            requires_grad=True,
        )
        legal = torch.tensor([[False, True, False, False, False, False, True]])
        law = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
        c = torch.tensor([[9.0, 0.2, 3.0, 4.0, 5.0, 6.0, 0.7]], dtype=torch.float64)
        delta = action_delta(law, legal, 1, c)
        gradient = torch.autograd.grad(delta, logits)[0]
        self.assertTrue(bool(torch.isfinite(delta)))
        self.assertTrue(bool(torch.isfinite(gradient).all()))
        self.assertTrue(bool((gradient[~legal] == 0).all()))
        with self.assertRaises(ValueError):
            action_delta(law, legal, 0, c)

    def test_critic_output_must_be_frozen_and_finite(self):
        logp = torch.zeros((1, 7), dtype=torch.float64, requires_grad=True).log_softmax(
            -1
        )
        legal = torch.ones((1, 7), dtype=torch.bool)
        with self.assertRaises(ValueError):
            action_delta(
                logp,
                legal,
                0,
                torch.zeros((1, 7), dtype=torch.float64, requires_grad=True),
            )
        bad = torch.zeros((1, 7), dtype=torch.float64)
        bad[0, 3] = torch.nan
        with self.assertRaises(ValueError):
            action_delta(logp, legal, 0, bad)

    def test_complete_paired_population_and_shared_owned_training_streams(self):
        self.assertEqual(len(all_runs()), 16)
        self.assertEqual(len(model_population()), 20)
        for ancestor, _, replicate in all_runs():
            for update in range(32):
                left = update_cases(ancestor, ARMS[0], replicate, update)
                right = update_cases(ancestor, ARMS[1], replicate, update)
                self.assertEqual(len(left), 5)
                self.assertEqual({case.budget for case in left}, set(BUDGETS))
                for a, b in zip(left, right, strict=True):
                    self.assertNotEqual(a.case_id, b.case_id)
                    self.assertEqual(
                        {k: v for k, v in asdict(a).items() if k != "arm"},
                        {k: v for k, v in asdict(b).items() if k != "arm"},
                    )
        self.assertEqual(len(evaluation_cases("SELECTION")), 15680)
        choices = {
            model["model_id"]: {str(budget): 0 for budget in BUDGETS}
            for model in model_population()
        }
        self.assertEqual(len(evaluation_cases("TEST", choices)), 25600)

    def test_empty_node_population_keeps_critic_adam_unchanged(self):
        # A boundary fixture, not an executed policy/model optimizer receipt.
        model = torch.nn.Module()
        model.register_parameter(
            "weight", torch.nn.Parameter(torch.tensor([1.0], dtype=torch.float64))
        )
        critic = ActionValueCritic()
        optimizer = make_critic_optimizer(critic)
        progress = critic_progress()
        before_model = tensor_digest(model.state_dict())
        before_critic = tensor_digest(critic.state_dict())
        before_optimizer = tensor_digest(optimizer.state_dict())
        frozen = freeze_critic(
            critic,
            progress,
            {
                "update": 0,
                "run_id": "component-only-empty-action-boundary",
                "source_sha256": "a" * 64,
                "model_sha256": before_model,
                "baseline_sha256": "b" * 64,
                "baseline_mean": 3.25,
            },
        )
        next_progress, receipt = fit_completed_batch(
            critic,
            optimizer,
            progress,
            frozen,
            [],
            model,
            {
                "optimizer_steps": 1,
                "model_before_sha256": before_model,
                "model_after_sha256": before_model,
                "critic_snapshot_sha256": frozen.receipt_sha256,
            },
        )
        self.assertEqual(receipt["optimizer_steps"], 0)
        self.assertEqual(receipt["nodes"], 0)
        self.assertEqual(next_progress["completed_batches"], 1)
        self.assertEqual(next_progress["optimizer_steps"], 0)
        self.assertEqual(next_progress["supervised_nodes"], 0)
        self.assertEqual(tensor_digest(critic.state_dict()), before_critic)
        self.assertEqual(tensor_digest(optimizer.state_dict()), before_optimizer)
        self.assertEqual(tensor_digest(model.state_dict()), before_model)


if __name__ == "__main__":
    unittest.main()
