"""Block-specific updates for the frozen sampled service-moment pilot.

The actor-risk arm is a registered blockwise intervention, not a joint gradient
of one scalar objective. Generator gradients retain the actor's live-state path.
"""

import math

import torch

from .model import supervised_loss, tensor_digest
from .sampled_learning_v3 import _anchor_surrogate, sampled_service_loss
from .sampled_training_plan_v3 import ARM_RULES


FROZEN_PREFIXES = ("critic.", "delivery_critic.")
ANCHOR_WEIGHT = 0.05


def parameter_groups(model):
    groups = {"actor": [], "generator": [], "frozen": []}
    for name, parameter in model.named_parameters():
        group = (
            "frozen"
            if name.startswith(FROZEN_PREFIXES)
            else ("actor" if name.startswith("actor.") else "generator")
        )
        parameter.requires_grad_(group != "frozen")
        groups[group].append((name, parameter))
    if any(not values for values in groups.values()):
        raise ValueError(
            "The sampled model must have actor, generator, and frozen critics"
        )
    return groups


def frozen_digest(model):
    return tensor_digest(
        {
            name: value
            for name, value in model.state_dict().items()
            if name.startswith(FROZEN_PREFIXES)
        }
    )


def make_optimizer(groups):
    return torch.optim.Adam(
        [
            {"params": [p for _, p in groups["actor"]], "lr": 0.001},
            {"params": [p for _, p in groups["generator"]], "lr": 0.00001},
        ],
        betas=(0.9, 0.999),
        eps=1e-8,
        weight_decay=0.0,
    )


def gradient_norm(values):
    values = [value for value in values if value is not None]
    if any(not bool(torch.isfinite(value).all()) for value in values):
        raise ValueError("A gradient norm has nonfinite inputs")
    scale = max((float(value.detach().abs().max()) for value in values), default=0.0)
    result = (
        scale
        * math.sqrt(
            math.fsum(
                float((value.detach() / scale).square().sum()) for value in values
            )
        )
        if scale
        else 0.0
    )
    if not math.isfinite(result):
        raise ValueError("Gradient norm exceeds the finite numeric domain")
    return result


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
    rules = ARM_RULES[arm]
    frozen_before = frozen_digest(model)
    risk, statistics, history_values = sampled_service_loss(
        model,
        replays,
        targets,
        snapshot,
        estimator=rules["estimator"],
        anchor_weight=0.0,
    )
    anchors = [
        supervised_loss(model, row.terminal_state, target)
        for row, target in zip(replays, targets, strict=True)
    ]
    anchor = torch.stack(
        [
            _anchor_surrogate(
                value, row.action_log_probability, row.kernel_log_probability
            )
            for value, row in zip(anchors, replays, strict=True)
        ]
    ).mean()
    if not bool(torch.isfinite(anchor)):
        raise ValueError("The complete pre-emission anchor is nonfinite")
    losses = {
        group: ANCHOR_WEIGHT * anchor + risk
        if rules[group + "_risk_weight"] == 1.0
        else ANCHOR_WEIGHT * anchor
        for group in ("actor", "generator")
    }
    optimizer.zero_grad(set_to_none=True)
    reference, path_norm = None, None
    if qualify:
        if rules["actor_risk_weight"] == rules["generator_risk_weight"]:
            parameters = [
                p for group in ("actor", "generator") for _, p in groups[group]
            ]
            reference = torch.autograd.grad(
                losses["actor"], parameters, retain_graph=True, allow_unused=True
            )
        path = sum((row.action_log_probability for row in replays), anchor * 0.0)
        path_grads = torch.autograd.grad(
            path,
            [p for _, p in groups["generator"]],
            retain_graph=True,
            allow_unused=True,
        )
        path_norm = gradient_norm(path_grads)
    gradients = {}
    for group in ("actor", "generator"):
        gradients[group] = torch.autograd.grad(
            losses[group],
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
            raise ValueError("Nonfinite raw gradient: reject the whole update")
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
            raise ValueError(
                "Block gradients differ from their shared scalar objective"
            )
    for group, values in gradients.items():
        for (name, parameter), value in zip(groups[group], values, strict=True):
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
            "Optimizer produced nonfinite parameters; retain failed state and stop"
        )
    if frozen_digest(model) != frozen_before or any(
        p.grad is not None for _, p in groups["frozen"]
    ):
        raise ValueError("A frozen critic changed or received a gradient")
    statistics.update(
        {
            "arm": arm,
            "rules": rules,
            "anchor_weight_both_groups": ANCHOR_WEIGHT,
            "mean_actual_anchor_objective": math.fsum(
                float(value.detach()) for value in anchors
            )
            / len(anchors),
            "group_surrogate_values": {
                name: float(value.detach()) for name, value in losses.items()
            },
            "gradient_norms": norms,
            "raw_core_gradient_tensors": len(raw_core),
            "generator_from_action_log_probability_l2": path_norm,
            "joint_block_gradients_match_shared_scalar": reference_equal,
            "critic_frozen_unchanged": True,
            "combined_global_clip": False,
            "unused_gradient_rule": "preserve autograd None; Adam skips absent gradients",
            "single_scalar_objective_gradient": rules["actor_risk_weight"]
            == rules["generator_risk_weight"],
            "anchor_only_risk_values_are_history_diagnostics": arm == "anchor_only",
        }
    )
    return statistics, history_values
