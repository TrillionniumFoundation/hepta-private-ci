"""A separate, predictably frozen seven-action value control variate.

The old model critics remain frozen. This module only fits detached completed
TRAIN supervision after the model's update, for use in the next batch. Its
prediction is not substituted for the actual delivered objective.
"""

import copy
from dataclasses import dataclass
import math

import torch
from torch import nn
from torch.nn import functional as F

from .budget_v3 import ACTIONS
from .contract import digest
from .model import tensor_digest
from .sampled_training_update_v3 import gradient_norm


CRITIC_SCHEMA = "hepta.action-conditional-value-critic.v1"
SNAPSHOT_SCHEMA = "hepta.action-conditional-value-critic-frozen-batch.v1"
EXPECTED_FEATURE_WIDTH = 12120


class ActionValueCritic(nn.Module):
    """Predict the raw registered action-score coefficient from public history."""

    def __init__(self, feature_width=EXPECTED_FEATURE_WIDTH):
        super().__init__()
        if type(feature_width) is not int or feature_width != EXPECTED_FEATURE_WIDTH:
            raise ValueError("This profile fixes the full-public width32/depth1 features")
        self.feature_width = feature_width
        # Explicit zeros do not draw global RNG or initialize the actor/model.
        self.weight = nn.Parameter(torch.zeros((len(ACTIONS), feature_width), dtype=torch.float64))
        self.bias = nn.Parameter(torch.zeros(len(ACTIONS), dtype=torch.float64))
        self.config = {
            "schema": CRITIC_SCHEMA,
            "feature_width": feature_width,
            "actions": list(ACTIONS),
            "input_transform": "tanh(features)/sqrt(feature_width)",
            "initialization": "explicit_zero_weights_and_bias_no_RNG",
            "target": "canonical_text_RB_risk_plus_0.05_pre_emission_anchor_before_baseline",
        }

    def forward(self, features):
        if (
            not torch.is_tensor(features)
            or features.device.type != "cpu"
            or features.dtype != torch.float64
            or features.ndim != 2
            or features.shape[1] != self.feature_width
            or not bool(torch.isfinite(features).all())
        ):
            raise ValueError("The critic requires finite CPU float64 public-history features")
        result = F.linear(torch.tanh(features) / math.sqrt(self.feature_width), self.weight, self.bias)
        if not bool(torch.isfinite(result).all()):
            raise ValueError("Nonfinite action-value prediction")
        return result


def make_critic_optimizer(critic):
    return torch.optim.Adam(
        critic.parameters(), lr=1e-3, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.0
    )


def critic_progress():
    return {"completed_batches": 0, "optimizer_steps": 0, "supervised_nodes": 0, "history_sha256": digest([])}


@dataclass(frozen=True)
class FrozenActionCritic:
    predictor: ActionValueCritic
    receipt: dict

    def validate(self):
        if (
            self.receipt.get("schema") != SNAPSHOT_SCHEMA
            or self.receipt.get("config") != self.predictor.config
            or self.receipt.get("critic_sha256") != tensor_digest(self.predictor.state_dict())
            or any(p.requires_grad or p.grad is not None for p in self.predictor.parameters())
            or self.predictor.training
        ):
            raise ValueError("Frozen pre-batch critic changed")

    def values(self, live_features):
        self.validate()
        # Only the prediction is stopped; the caller retains this same live
        # feature tensor for the actor, with no actor-state detach.
        with torch.no_grad():
            values = self.predictor(live_features).detach().clone()
        return values


def freeze_critic(critic, progress, binding):
    if (
        set(progress) != {"completed_batches", "optimizer_steps", "supervised_nodes", "history_sha256"}
        or any(type(progress[k]) is not int or progress[k] < 0 for k in ("completed_batches", "optimizer_steps", "supervised_nodes"))
        or progress["optimizer_steps"] > progress["completed_batches"]
        or binding.get("update") != progress["completed_batches"]
        or not binding.get("baseline_sha256")
        or not binding.get("model_sha256")
        or not binding.get("source_sha256")
        or not binding.get("run_id")
    ):
        raise ValueError("Critic snapshot must bind the complete committed past and next batch")
    predictor = copy.deepcopy(critic)
    predictor.eval()
    for parameter in predictor.parameters():
        parameter.requires_grad_(False)
        parameter.grad = None
    receipt = {
        "schema": SNAPSHOT_SCHEMA,
        "config": copy.deepcopy(critic.config),
        "critic_sha256": tensor_digest(critic.state_dict()),
        "progress": copy.deepcopy(progress),
        "binding": copy.deepcopy(binding),
        "information": "frozen_before_all_current_batch_actual_requests",
        "same_batch_or_future_supervision_used": False,
    }
    frozen = FrozenActionCritic(predictor, receipt)
    frozen.validate()
    return frozen


def fit_completed_batch(critic, optimizer, progress, frozen, rows, model):
    """One auxiliary MSE step after model.step; never fit the current estimator."""
    frozen.validate()
    if frozen.receipt["progress"] != progress or frozen.receipt["critic_sha256"] != tensor_digest(critic.state_dict()):
        raise ValueError("The critic was fitted before its current model update completed")
    before_model = tensor_digest(model.state_dict())
    before_model_gradients = tensor_digest({name: p.grad for name, p in model.named_parameters()})
    before = tensor_digest(critic.state_dict())
    optimizer_before = tensor_digest(optimizer.state_dict())
    observed = [0] * len(ACTIONS)
    for row in rows:
        if (
            not torch.is_tensor(row["features"])
            or row["features"].requires_grad
            or row["features"].grad_fn is not None
            or row["features"].shape != (1, critic.feature_width)
            or type(row["action"]) is not int
            or not 0 <= row["action"] < len(ACTIONS)
            or type(row["F_raw"]) is not float
            or not math.isfinite(row["F_raw"])
            or row["critic_snapshot_sha256"] != digest(frozen.receipt)
            or not row["case_id"]
        ):
            raise ValueError("Critic supervision must be complete detached actual TRAIN nodes")
        observed[row["action"]] += 1
    raw_norm, clipped_norm, before_loss, after_loss = None, None, None, None
    if rows:
        features = torch.cat([row["features"] for row in rows], dim=0)
        selected = torch.tensor([row["action"] for row in rows], dtype=torch.long)
        target = torch.tensor([row["F_raw"] for row in rows], dtype=torch.float64)
        prediction = critic(features).gather(1, selected[:, None]).reshape(-1)
        loss = (prediction - target).square().mean()
        if not bool(torch.isfinite(loss)):
            raise ValueError("Nonfinite critic MSE; retain the failed joint batch")
        optimizer.zero_grad(set_to_none=True)
        parameters = list(critic.parameters())
        gradients = torch.autograd.grad(loss, parameters, allow_unused=False)
        if any(not bool(torch.isfinite(g).all()) for g in gradients):
            raise ValueError("Nonfinite critic gradient")
        raw_norm = gradient_norm(gradients)
        for parameter, value in zip(parameters, gradients, strict=True):
            parameter.grad = value.detach().clone()
        torch.nn.utils.clip_grad_norm_(parameters, 5.0, error_if_nonfinite=True)
        clipped_norm = gradient_norm([p.grad for p in parameters])
        before_loss = float(loss.detach())
        optimizer.step()
        if any(not bool(torch.isfinite(p).all()) for p in parameters):
            raise ValueError("Critic optimizer produced nonfinite parameters")
        with torch.no_grad():
            after_loss = float((critic(features).gather(1, selected[:, None]).reshape(-1) - target).square().mean())
        if not math.isfinite(after_loss):
            raise ValueError("Critic post-update MSE is nonfinite")
        optimizer.zero_grad(set_to_none=True)
    elif tensor_digest(optimizer.state_dict()) != optimizer_before:
        raise ValueError("An empty action population changed critic optimizer state")
    if tensor_digest(model.state_dict()) != before_model or tensor_digest({name: p.grad for name, p in model.named_parameters()}) != before_model_gradients:
        raise ValueError("Detached critic fitting changed the model or its gradients")
    frozen.validate()
    row_identities = [
        {key: value for key, value in row.items() if key != "features"} | {"features_sha256": tensor_digest(row["features"])}
        for row in rows
    ]
    new_progress = {
        "completed_batches": progress["completed_batches"] + 1,
        "optimizer_steps": progress["optimizer_steps"] + int(bool(rows)),
        "supervised_nodes": progress["supervised_nodes"] + len(rows),
        "history_sha256": digest({"prior": progress["history_sha256"], "snapshot": digest(frozen.receipt), "rows": row_identities}),
    }
    receipt = {
        "schema": "hepta.action-conditional-critic-post-model-fit.v1",
        "frozen_snapshot_sha256": digest(frozen.receipt),
        "critic_before_sha256": before,
        "critic_after_sha256": tensor_digest(critic.state_dict()),
        "optimizer_before_sha256": optimizer_before,
        "optimizer_after_sha256": tensor_digest(optimizer.state_dict()),
        "model_before_and_after_sha256": before_model,
        "model_gradients_before_and_after_sha256": before_model_gradients,
        "nodes": len(rows),
        "action_counts": dict(zip(ACTIONS, observed, strict=True)),
        "optimizer_steps": int(bool(rows)),
        "raw_gradient_l2": raw_norm,
        "clipped_gradient_l2": clipped_norm,
        "MSE_before": before_loss,
        "MSE_after": after_loss,
        "progress_before": copy.deepcopy(progress),
        "progress_after": new_progress,
        "supervision_rows": row_identities,
        "in_sample_MSE_is_conditional_value_accuracy": False,
        "model_updated_before_critic_fit": True,
    }
    return new_progress, receipt
