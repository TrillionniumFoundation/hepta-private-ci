"""One common delivered-risk media-CV plus complete anchor gradient update."""

import math

import torch

from .sampled_service_media_cv_v4 import sampled_service_cv_loss
from .sampled_training_update_v3 import frozen_digest, gradient_norm


def apply_update(
    model,
    optimizer,
    groups,
    replays,
    targets,
    snapshot,
    arm,
    *,
    qualify=False,
    persist_raw_core=None,
):
    if arm != "joint_media_cv_anchor":
        raise ValueError("This new update implements only the fixed media-CV arm")
    frozen_before = frozen_digest(model)
    loss, statistics, history_values = sampled_service_cv_loss(
        model, replays, targets, snapshot, coefficient=1.0, anchor_weight=0.05
    )
    if not bool(torch.isfinite(loss)):
        raise ValueError("The complete same-objective CV/anchor graph is nonfinite")
    optimizer.zero_grad(set_to_none=True)
    reference, path_norm = None, None
    if qualify:
        parameters = [p for group in ("actor", "generator") for _, p in groups[group]]
        reference = torch.autograd.grad(
            loss, parameters, retain_graph=True, allow_unused=True
        )
        path = sum((row.action_log_probability for row in replays), loss * 0.0)
        path_gradients = torch.autograd.grad(
            path,
            [p for _, p in groups["generator"]],
            retain_graph=True,
            allow_unused=True,
        )
        path_norm = gradient_norm(path_gradients)
    gradients = {}
    for group in ("actor", "generator"):
        gradients[group] = torch.autograd.grad(
            loss,
            [p for _, p in groups[group]],
            retain_graph=group == "actor",
            allow_unused=True,
        )
    raw_core = {
        name: None if value is None else value.detach().clone()
        for (name, _), value in zip(
            groups["generator"], gradients["generator"], strict=True
        )
        if name.startswith("core.")
    }
    if persist_raw_core is not None:
        persist_raw_core(raw_core)
    for values in gradients.values():
        if any(
            value is not None and not bool(torch.isfinite(value).all())
            for value in values
        ):
            raise ValueError("Nonfinite raw CV gradient: reject the whole update")
    reference_equal = None
    if reference is not None:
        actual = (*gradients["actor"], *gradients["generator"])
        reference_equal = all(
            (left is None and right is None)
            or (
                left is not None
                and right is not None
                and torch.allclose(left, right, atol=1e-10, rtol=1e-10)
            )
            for left, right in zip(actual, reference, strict=True)
        )
        if not reference_equal:
            raise ValueError("CV block gradients differ from their one complete scalar")
    for group, values in gradients.items():
        for (_, parameter), value in zip(groups[group], values, strict=True):
            parameter.grad = None if value is None else value.detach().clone()
    norms = {}
    for group in ("actor", "generator"):
        parameters = [p for _, p in groups[group]]
        before = gradient_norm([p.grad for p in parameters])
        torch.nn.utils.clip_grad_norm_(parameters, 5.0, error_if_nonfinite=True)
        norms[group] = {
            "raw_l2": before,
            "clipped_l2": gradient_norm([p.grad for p in parameters]),
            "unused_parameters": sum(p.grad is None for p in parameters),
        }
    optimizer.step()
    if any(not bool(torch.isfinite(p).all()) for p in model.parameters()):
        raise ValueError(
            "CV optimizer produced nonfinite parameters; retain failed state"
        )
    if frozen_digest(model) != frozen_before or any(
        p.grad is not None for _, p in groups["frozen"]
    ):
        raise ValueError("A frozen critic changed or received a CV gradient")
    value = float(loss.detach())
    if not math.isfinite(value):
        raise ValueError("Complete scalar became nonfinite")
    statistics.update(
        {
            "arm": arm,
            "rules": {
                "estimator": "text_rb_raw_media_cv",
                "actor_risk_weight": 1.0,
                "generator_risk_weight": 1.0,
                "coefficient": 1.0,
            },
            "anchor_weight_both_groups": 0.05,
            "group_surrogate_values": {"actor": value, "generator": value},
            "gradient_norms": norms,
            "raw_core_gradient_tensors": len(raw_core),
            "generator_from_action_log_probability_l2": path_norm,
            "joint_block_gradients_match_shared_scalar": reference_equal,
            "critic_frozen_unchanged": True,
            "combined_global_clip": False,
            "unused_gradient_rule": "preserve autograd None; Adam skips absent gradients",
            "single_scalar_objective_gradient": True,
            "optimizer_steps": 1,
            "old_study_endpoint_or_history_updated": False,
        }
    )
    return statistics, history_values
