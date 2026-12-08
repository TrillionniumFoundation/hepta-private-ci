"""Action-conditional control variates on the complete delivered media-CV loss.

The correction has an identically zero forward value. Its conditional expected
first derivative is zero under the registered categorical law; it does not
replace the actual delivered risk, anchor, global-H or emission estimator.
"""

import math

import torch

from .budget_v3 import ACTIONS
from .contract import digest
from .model import supervised_loss, tensor_digest
from .sampled_action_cv_reference_media_v1 import sampled_service_cv_loss
from .sampled_action_cv_replay_v1 import ActionLearningReplay


ANCHOR_WEIGHT = 0.05


def action_delta(log_probabilities, legal, selected_action, frozen_values):
    """Full legal categorical sum, with the same live selected log probability."""
    if (
        log_probabilities.shape != (1, len(ACTIONS))
        or legal.shape != log_probabilities.shape
        or legal.dtype != torch.bool
        or frozen_values.shape != log_probabilities.shape
        or frozen_values.requires_grad
        or frozen_values.grad_fn is not None
        or type(selected_action) is not int
        or not 0 <= selected_action < len(ACTIONS)
        or not bool(legal[0, selected_action])
        or not bool(torch.isfinite(log_probabilities[legal]).all())
        or not bool(torch.isfinite(frozen_values).all())
        or not bool((log_probabilities[legal].exp() > 0).all())
        or log_probabilities.dtype != torch.float64
        or log_probabilities.device.type != "cpu"
        or frozen_values.dtype != torch.float64
        or frozen_values.device.type != "cpu"
    ):
        raise ValueError(
            "The full legal live law and detached pre-action critic are required"
        )
    # Select legal entries before multiplying, so an illegal -infinity score
    # can never appear as the undefined product zero * -infinity.
    exact_sum = (log_probabilities[legal].exp() * frozen_values[legal]).sum()
    selected = frozen_values[0, selected_action] * log_probabilities[0, selected_action]
    delta = exact_sum - selected
    if not bool(torch.isfinite(delta)):
        raise ValueError("Nonfinite conditional control variate")
    return delta


def _validate_capture(captured, frozen):
    if (
        type(captured) is not ActionLearningReplay
        or captured.critic_snapshot_sha256 != frozen.receipt_sha256
    ):
        raise ValueError("Wrong replay or frozen critic owner")
    record = captured.base.record
    binding = frozen.receipt["binding"]
    if (
        record["parameter_snapshot_sha256"] != binding["model_sha256"]
        or record["learning_baseline_sha256"] != binding["baseline_sha256"]
        or record["learning_baseline_receipt"]["mean"] != binding["baseline_mean"]
    ):
        raise ValueError(
            "The current episode did not bind this pre-batch model and baseline"
        )
    expected = [i for i, row in enumerate(record["actions"]) if row["stochastic_draw"]]
    if [node.action_index for node in captured.action_nodes] != expected:
        raise ValueError("Missing, duplicate or extra stochastic action nodes")
    scores = [
        term for term in captured.base.conditional_scores if term["kind"] == "action"
    ]
    if len(scores) != len(expected):
        raise ValueError(
            "Captured nodes differ from the original action score population"
        )
    for node, score in zip(captured.action_nodes, scores, strict=True):
        row = record["actions"][node.action_index]
        if (
            node.critic_snapshot_sha256 != frozen.receipt_sha256
            or node.before_state_sha256 != row["before_state_sha256"]
            or ACTIONS[node.selected_action] != row["selected_action"]
            or node.legal[0].tolist() != row["legal_mask"]
            or node.log_probabilities.exp()[0].detach().tolist()
            != row["joint_action_probabilities"]
            or node.features.shape != (1, frozen.predictor.feature_width)
            or not node.features.requires_grad
            or node.features.grad_fn is None
            or not node.log_probabilities.requires_grad
            or tensor_digest(node.critic_residual_values)
            != tensor_digest(frozen.values(node.features))
            or not torch.equal(
                node.log_probabilities[0, node.selected_action].detach(),
                score["log_probability"].detach(),
            )
        ):
            raise ValueError(
                "A live pre-action feature, score or critic snapshot changed"
            )


def action_cv_loss(
    model, captures, targets, snapshot, frozen, *, coefficient, case_ids
):
    """Return loss, receipt, canonical history values and detached critic labels.

    A node sum belongs to its episode; the five complete episode corrections
    are then averaged. Critic fitting is deliberately outside this function.
    """
    if type(coefficient) not in (int, float) or coefficient not in (0.0, 1.0):
        raise ValueError("The preregistered action coefficient is exactly zero or one")
    if len(captures) != len(case_ids) or len(set(case_ids)) != len(case_ids):
        raise ValueError("Every complete actual replay needs one unique declared case")
    frozen.validate()
    if (
        frozen.receipt["binding"]["model_sha256"] != tensor_digest(model.state_dict())
        or frozen.receipt["binding"]["baseline_sha256"] != digest(snapshot.receipt())
        or frozen.receipt["binding"]["baseline_mean"] != float(snapshot.mean)
    ):
        raise ValueError(
            "Frozen critic was not registered for this complete pre-update batch"
        )
    for captured in captures:
        _validate_capture(captured, frozen)
    replays = [captured.base for captured in captures]
    reference, original_statistics, risk_values = sampled_service_cv_loss(
        model, replays, targets, snapshot, coefficient=1.0, anchor_weight=ANCHOR_WEIGHT
    )
    corrections, rows, episode_receipts = [], [], []
    any_nonzero = False
    for captured, target, risk_value, case_id in zip(
        captures, targets, risk_values, case_ids, strict=True
    ):
        anchor_value = float(
            supervised_loss(model, captured.base.terminal_state, target).detach()
        )
        raw_value = float(risk_value) + ANCHOR_WEIGHT * anchor_value
        used_value = raw_value - float(snapshot.mean)
        if not all(
            math.isfinite(value) for value in (anchor_value, raw_value, used_value)
        ):
            raise ValueError("Nonfinite registered action coefficient")
        terms, node_receipts = [], []
        for node in captured.action_nodes:
            values = node.critic_residual_values
            delta = action_delta(
                node.log_probabilities, node.legal, node.selected_action, values
            )
            is_nonzero = bool((values[node.legal] != 0).any())
            any_nonzero = any_nonzero or is_nonzero
            # The parentheses are essential: subtraction occurs before adding
            # to the original loss and therefore cannot round its old value.
            terms.append(float(coefficient) * (delta - delta.detach()))
            baseline = float(snapshot.mean)
            row = {
                "case_id": case_id,
                "action_index": node.action_index,
                "action": node.selected_action,
                "features": node.features.detach().clone(),
                "F_raw": raw_value,
                "baseline": baseline,
                "F_used": used_value,
                "critic_snapshot_sha256": frozen.receipt_sha256,
                "features_sha256": tensor_digest(node.features),
                "before_state_sha256": node.before_state_sha256,
                "legal_mask": node.legal[0].tolist(),
                "predicted_residuals": values[0].tolist(),
                "predicted_raw_values": (values[0] + baseline).tolist(),
            }
            rows.append(row)
            node_receipts.append(
                {key: value for key, value in row.items() if key != "features"}
                | {
                    "delta_forward_value": float(delta.detach()),
                    "zero_forward_correction": float(terms[-1].detach()),
                    "stochastic_node": True,
                }
            )
        episode_correction = (
            torch.stack(terms).sum() if terms else reference.new_zeros(())
        )
        corrections.append(episode_correction)
        episode_receipts.append(
            {
                "case_id": case_id,
                "nodes": node_receipts,
                "node_count": len(node_receipts),
                "canonical_risk": float(risk_value),
                "pre_emission_anchor": anchor_value,
                "F_raw": raw_value,
                "baseline": float(snapshot.mean),
                "F_used": used_value,
                "summed_correction_forward_value": float(episode_correction.detach()),
            }
        )
    # Preserve the exact old autograd object, including None/real-zero status,
    # for either coefficient zero or a zero residual head at any baseline.
    unchanged_graph = coefficient == 0.0 or not any_nonzero
    correction = torch.stack(corrections).mean()
    if float(correction.detach()) != 0.0:
        raise ValueError("The action control variate changed the numeric objective")
    loss = reference if unchanged_graph else reference + correction
    if tensor_digest(loss.detach()) != tensor_digest(reference.detach()):
        raise ValueError(
            "The complete original surrogate value must remain byte identical"
        )
    frozen.validate()
    statistics = {
        **original_statistics,
        "schema": "hepta.action-conditional-cv-complete-loss.v1",
        "action_coefficient": float(coefficient),
        "frozen_action_critic_sha256": frozen.receipt_sha256,
        "original_media_cv_statistics": original_statistics,
        "action_episodes": episode_receipts,
        "action_nodes": len(rows),
        "correction_aggregation": "sum_each_episode_then_mean_complete_episodes",
        "numeric_loss_byte_identical": True,
        "returned_original_graph": unchanged_graph,
        "same_batch_critic_fit": False,
        "action_state_detached": False,
        "objective_replaced_by_critic": False,
    }
    return loss, statistics, risk_values, rows, reference
