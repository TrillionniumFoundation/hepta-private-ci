"""One common-scalar model update, followed by separately owned critic fitting."""

from dataclasses import replace

import torch

from .model import tensor_digest
from .sampled_action_cv_loss_v1 import action_cv_loss
from .sampled_action_cv_critic_v1 import ActionValueCritic, freeze_critic
from .sampled_action_cv_plan_v1 import GRADIENT_TOLERANCE
from .sampled_training_update_v3 import frozen_digest, gradient_norm


def same_gradients(left, right, *, byte_exact=False):
    if len(left) != len(right):
        return False
    for a, b in zip(left, right, strict=True):
        if a is None or b is None:
            if a is not None or b is not None:
                return False
        elif a.shape != b.shape or a.dtype != b.dtype or a.device != b.device:
            return False
        elif byte_exact:
            if tensor_digest(a) != tensor_digest(b):
                return False
        elif not torch.allclose(
            a,
            b,
            atol=GRADIENT_TOLERANCE["absolute"],
            rtol=GRADIENT_TOLERANCE["relative"],
        ):
            return False
    return True


def apply_update(
    model,
    optimizer,
    groups,
    captures,
    targets,
    snapshot,
    frozen,
    *,
    coefficient,
    case_ids,
    qualify=False,
    persist_raw_core=None,
    optimizer_event=None,
):
    before_model = tensor_digest(model.state_dict())
    before_optimizer = tensor_digest(optimizer.state_dict())
    before_frozen = frozen_digest(model)
    before_rng = tensor_digest(torch.get_rng_state())
    loss, statistics, history_values, supervision, original_loss = action_cv_loss(
        model,
        captures,
        targets,
        snapshot,
        frozen,
        coefficient=coefficient,
        case_ids=case_ids,
    )
    if not bool(torch.isfinite(loss)):
        raise ValueError("Nonfinite complete action-CV objective")
    optimizer.zero_grad(set_to_none=True)
    parameters = [
        parameter for group in ("actor", "generator") for _, parameter in groups[group]
    ]
    reference, path_norm, zero_control_equal, zero_head_embedding = (
        None,
        None,
        None,
        None,
    )
    if qualify:
        reference = torch.autograd.grad(
            loss, parameters, retain_graph=True, allow_unused=True
        )
        original = torch.autograd.grad(
            original_loss, parameters, retain_graph=True, allow_unused=True
        )
        if statistics["returned_original_graph"]:
            zero_control_equal = same_gradients(reference, original, byte_exact=True)
            if not zero_control_equal:
                raise ValueError(
                    "Zero coefficient/head changed exact named gradients or None status"
                )
        # A separate offline embedding probe at this actual historical b. Its
        # zero head is never used to execute, train, or replace the live critic.
        zero_predictor = ActionValueCritic()
        zero_frozen = freeze_critic(
            zero_predictor, frozen.receipt["progress"], frozen.receipt["binding"]
        )
        zero_captures = [
            replace(
                captured,
                critic_snapshot_sha256=zero_frozen.receipt_sha256,
                action_nodes=tuple(
                    replace(
                        node,
                        critic_snapshot_sha256=zero_frozen.receipt_sha256,
                        critic_residual_values=zero_frozen.values(node.features),
                    )
                    for node in captured.action_nodes
                ),
            )
            for captured in captures
        ]
        zero_loss, zero_statistics, _, _, _ = action_cv_loss(
            model,
            zero_captures,
            targets,
            snapshot,
            zero_frozen,
            coefficient=1.0,
            case_ids=case_ids,
        )
        zero_gradients = torch.autograd.grad(
            zero_loss, parameters, retain_graph=True, allow_unused=True
        )
        zero_head_embedding = {
            "baseline_mean": float(snapshot.mean),
            "zero_head_original_graph": zero_statistics["returned_original_graph"],
            "numeric_loss_byte_equal": tensor_digest(zero_loss.detach())
            == tensor_digest(original_loss.detach()),
            "named_gradients_and_None_byte_equal": same_gradients(
                zero_gradients, original, byte_exact=True
            ),
            "parameters": len(parameters),
            "parameter_elements": sum(p.numel() for p in parameters),
            "actual_requests_added": 0,
            "critic_or_model_updated": False,
        }
        if not all(
            zero_head_embedding[key]
            for key in (
                "zero_head_original_graph",
                "numeric_loss_byte_equal",
                "named_gradients_and_None_byte_equal",
            )
        ):
            raise ValueError(
                "A zero residual critic failed exact embedding at the actual frozen baseline"
            )
        path = sum(
            (captured.base.action_log_probability for captured in captures), loss * 0.0
        )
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
        name: None if gradient is None else gradient.detach().clone()
        for (name, _), gradient in zip(
            groups["generator"], gradients["generator"], strict=True
        )
        if name.startswith("core.")
    }
    if persist_raw_core is not None:
        persist_raw_core(raw_core)
    if any(
        gradient is not None and not bool(torch.isfinite(gradient).all())
        for values in gradients.values()
        for gradient in values
    ):
        raise ValueError(
            "Nonfinite raw model gradient; retain the complete failed batch"
        )
    common_scalar_equal = None
    if reference is not None:
        common_scalar_equal = same_gradients(
            (*gradients["actor"], *gradients["generator"]), reference
        )
        if not common_scalar_equal:
            raise ValueError(
                "Actor/generator blocks do not match their complete common scalar"
            )
    norms = {}
    for group, values in gradients.items():
        for (_, parameter), gradient in zip(groups[group], values, strict=True):
            parameter.grad = None if gradient is None else gradient.detach().clone()
        block = [p for _, p in groups[group]]
        raw_norm = gradient_norm([p.grad for p in block])
        torch.nn.utils.clip_grad_norm_(block, 5.0, error_if_nonfinite=True)
        norms[group] = {
            "raw_l2": raw_norm,
            "clipped_l2": gradient_norm([p.grad for p in block]),
            "unused_parameters": sum(p.grad is None for p in block),
        }
    if optimizer_event is not None:
        optimizer_event("model", "started")
    optimizer.step()
    if optimizer_event is not None:
        optimizer_event("model", "returned")
    if any(not bool(torch.isfinite(p).all()) for p in model.parameters()):
        raise ValueError("Model optimizer produced nonfinite parameters")
    if frozen_digest(model) != before_frozen or any(
        p.grad is not None for _, p in groups["frozen"]
    ):
        raise ValueError("The original frozen model critics changed")
    if tensor_digest(torch.get_rng_state()) != before_rng:
        raise ValueError("Replay/gradient/model optimizer consumed global random state")
    frozen.validate()
    statistics.update(
        {
            "optimizer_steps": 1,
            "model_before_sha256": before_model,
            "model_after_sha256": tensor_digest(model.state_dict()),
            "model_optimizer_before_sha256": before_optimizer,
            "model_optimizer_after_sha256": tensor_digest(optimizer.state_dict()),
            "critic_snapshot_sha256": frozen.receipt_sha256,
            "gradient_norms": norms,
            "raw_core_gradient_tensors": len(raw_core),
            "generator_from_action_log_probability_l2": path_norm,
            "joint_block_gradients_match_shared_scalar": common_scalar_equal,
            "zero_control_gradients_byte_identical": zero_control_equal,
            "zero_head_embedding": zero_head_embedding,
            "critic_frozen_unchanged": True,
            "combined_global_clip": False,
            "unused_gradient_rule": "preserve autograd None; Adam skips absent gradients",
            "single_scalar_objective_gradient": True,
            "global_RNG_unchanged": True,
            "critic_fitting_not_yet_performed": True,
            "full_scalar_value": float(loss.detach()),
            "original_media_cv_scalar_value": float(original_loss.detach()),
        }
    )
    return statistics, history_values, supervision
