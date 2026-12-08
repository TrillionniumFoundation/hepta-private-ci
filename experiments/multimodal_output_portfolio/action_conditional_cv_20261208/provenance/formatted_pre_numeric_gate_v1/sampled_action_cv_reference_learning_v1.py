# Explicit independent action-CV/logmass owner; inherited source remains byte exact.
"""Explicit service-objective learning for logical-clock sampled episodes.

This new loss does not overwrite actual full-net returns. Its mathematical
gradient target is the ideal registered fault-free service law, with separate
operational/transport failure coverage. Every unsupported row rejects the
entire supplied batch. There is no success filtering or same-batch baseline.
"""

import hashlib
import math
from pathlib import Path

import torch

from .budget_v3 import ACTIONS, FEES, UNIT
from .contract import digest
from .model import CLASSES, supervised_loss, tensor_digest
from .predictable_baseline_v3 import FrozenResidualBaseline
from .sampled_action_cv_execution_v1 import (
    RestorationObserver,
    model_execution_snapshot,
    observer_snapshot,
)
from .sampled_action_cv_reference_replay_v1 import SampledLearningReplay
from .sampled_action_cv_runtime_v1 import TRAJECTORY_SCHEMA


PROFILE = "hepta.action-cv-logmass.reference-service-moment-learning.v1"
GAMMA = 2.0


class UnsupportedSampledLoss(ValueError):
    """Retain the complete batch and stop its update; never remove a bad row."""


def _require(condition, message):
    if not condition:
        raise UnsupportedSampledLoss(message)


def _scalar(value, label):
    _require(
        isinstance(value, torch.Tensor)
        and value.numel() == 1
        and value.dtype == torch.float64
        and value.device.type == "cpu"
        and bool(torch.isfinite(value).all()),
        f"{label} must be a finite CPU float64 scalar",
    )
    return value.reshape(())


def _baseline(snapshot, count):
    _require(
        type(snapshot) is FrozenResidualBaseline,
        "Use the exact frozen pre-request historical snapshot",
    )
    _require(
        type(snapshot.update) is int
        and snapshot.update >= 0
        and type(snapshot.expected_episodes) is int
        and snapshot.expected_episodes == count
        and type(snapshot.prior_updates) is int
        and snapshot.prior_updates == snapshot.update
        and type(snapshot.prior_episodes) is int
        and snapshot.prior_episodes >= snapshot.prior_updates,
        "The frozen baseline must cover the complete declared batch and preceding updates",
    )
    _require(
        type(snapshot.mean) in (int, float)
        and math.isfinite(snapshot.mean)
        and type(snapshot.strength) in (int, float)
        and snapshot.strength == 1.0,
        "This service-risk history uses one fixed strength=1 and a finite prior mean",
    )
    _require(
        type(snapshot.history_sha256) is str
        and len(snapshot.history_sha256) == 64
        and set(snapshot.history_sha256) <= set("0123456789abcdef"),
        "Missing historical baseline identity",
    )
    _require(
        snapshot.update != 0 or snapshot.prior_episodes == 0 and snapshot.mean == 0.0,
        "The first update must have an empty, zero historical baseline",
    )
    return snapshot.receipt()


def _validate_batch(model, replays, targets, snapshot):
    _require(
        torch.is_grad_enabled(),
        "Learning loss requires an explicit autograd replay context",
    )
    _require(
        type(replays) in (list, tuple)
        and type(targets) in (list, tuple)
        and len(replays) > 0
        and len(replays) == len(targets),
        "Supply the complete nonempty batch and every target",
    )
    receipt = _baseline(snapshot, len(replays))
    receipt_sha = digest(receipt)
    try:
        execution_sha = digest(model_execution_snapshot(model))
    except Exception as exc:
        raise UnsupportedSampledLoss(
            "Current sampled model execution contract failed"
        ) from exc
    observers, owned_targets, identities = [], [], set()
    for replay, target in zip(replays, targets, strict=True):
        _require(
            type(replay) is SampledLearningReplay,
            "Only source-bound sampled learning replays are supported",
        )
        record = replay.record
        _require(
            record.get("schema") == TRAJECTORY_SCHEMA
            and record.get("failure") is None
            and record.get("declared_qualification_fault") is None,
            "An unsupported failure/old profile rejects the entire batch; never keep only successes",
        )
        _require(
            record["profile"].get("resource_observation") == "logical_zero"
            and record["profile"].get("gamma") == GAMMA
            and record.get("emission_law") == "stochastic"
            and record.get("strategy") in {"dynamic", "fixed", "stop0"},
            "The service learner requires logical clocks, gamma=2 and the declared stochastic emission law",
        )
        _require(
            record.get("autograd_enabled_at_entry") is False,
            "Training must reconstruct a graph-free deployed episode, not charge an autograd rollout",
        )
        _require(
            record.get("profile_sha256") == digest(record["profile"]),
            "Execution profile digest changed",
        )
        _require(
            record.get("model_execution_snapshot_sha256") == execution_sha
            and digest(record["model_execution_snapshot"]) == execution_sha,
            "Replay was not generated by this exact frozen model behavior/parameter snapshot",
        )
        _require(
            record.get("learning_baseline_receipt") == receipt
            and record.get("learning_baseline_sha256") == receipt_sha,
            "Every request must bind the same baseline frozen before this batch's requests",
        )
        identity = digest(record)
        _require(
            identity not in identities,
            "A replay row was duplicated instead of retaining the entire population",
        )
        identities.add(identity)
        try:
            registered = record["observer_snapshot"]
            observer = RestorationObserver(
                target, namespace=registered["namespace"], source_id=record["source_id"]
            )
            observer_identity = observer_snapshot(observer)
        except Exception as exc:
            raise UnsupportedSampledLoss(
                "Invalid target/registered observer binding"
            ) from exc
        _require(
            observer_identity == registered
            and digest(observer_identity) == record["observer_snapshot_sha256"],
            "Training target hash/source/namespace differs from the actual registered observer",
        )
        try:
            observed = observer(replay.readback)
            model.validate_state(replay.terminal_state)
        except Exception as exc:
            raise UnsupportedSampledLoss(
                "Invalid delivered readback or terminal state"
            ) from exc
        _require(
            observed == record["observed_utility"]
            and replay.terminal_state.stopped
            and tensor_digest(replay.terminal_state.tensors())
            == record["terminal_state_sha256"],
            "Delivered utility or terminal replay state changed",
        )
        _require(
            type(record.get("service_cost")) in (int, float)
            and math.isfinite(record["service_cost"])
            and record["service_cost"]
            == record["budget"]["spent_service_credits"] * UNIT
            and sum(event["service_credits"] for event in record["events"])
            == record["budget"]["spent_service_credits"]
            and all(
                type(event["service_credits"]) is int
                and event["service_credits"] == FEES[event["action"]]
                and event["service_cost"] == FEES[event["action"]] * UNIT
                for event in record["events"]
            )
            and record["budget"]["phase"] == "delivered"
            and record["service_only_return"] == observed - record["service_cost"],
            "Separate service account/return changed",
        )
        _require(
            type(record.get("net_return")) in (int, float)
            and math.isfinite(record["net_return"]),
            "The original actual full-net return must remain finite and present",
        )
        expected = []
        for index, action in enumerate(record["actions"]):
            control = action["control"]
            _require(
                control["elapsed_cpu_seconds"]
                == control["elapsed_wall_seconds"]
                == 0.0,
                "Measured resource clocks are not allowed in this ideal service gradient profile",
            )
            if action["stochastic_draw"]:
                expected.append(("action", index, None))
            if action["selected_action"] in ACTIONS[:5]:
                expected.extend(
                    ("kernel", index, layer) for layer in range(model.config["depth"])
                )
        actual = [
            (term.get("kind"), term.get("action_index"), term.get("layer"))
            for term in replay.conditional_scores
        ]
        _require(
            actual == expected,
            "A sampled action or core-layer event score is missing/duplicated",
        )
        scores = {
            name: _scalar(getattr(replay, name + "_log_probability"), name)
            for name in ("action", "kernel", "media", "text", "joint")
        }
        for kind in ("action", "kernel"):
            terms = [
                _scalar(term["log_probability"], kind)
                for term in replay.conditional_scores
                if term["kind"] == kind
            ]
            total = torch.stack(terms).sum() if terms else scores[kind].new_zeros(())
            _require(
                torch.allclose(
                    total.detach(), scores[kind].detach(), atol=1e-10, rtol=0
                ),
                "Conditional score inventory and aggregate differ",
            )
        _require(
            torch.allclose(
                (
                    scores["action"]
                    + scores["kernel"]
                    + scores["media"]
                    + scores["text"]
                ).detach(),
                scores["joint"].detach(),
                atol=1e-10,
                rtol=0,
            ),
            "Terminal media/text partition does not reconstruct the original joint score",
        )
        observers.append(observer)
        # Independent cloned fixed values, with no accidental target graph.
        owned_targets.append(
            {name: value.detach().clone() for name, value in target.items()}
        )
    return receipt, observers, owned_targets


def _score_surrogate(risk, action, kernel, media, text, baseline):
    return (risk - baseline).detach() * (action + kernel + media + text)


def _text_rb_surrogate(risk, action, kernel, media, baseline):
    return risk + (risk - baseline).detach() * (action + kernel + media)


def _anchor_surrogate(anchor, action, kernel):
    return anchor + anchor.detach() * (action + kernel)


def _text_pattern_expectation(probabilities, constants):
    """Exact four correctness-pattern sum; constants are detached risk values.

    This respects the registered observer's finite-precision utility arithmetic
    instead of replacing its final float32 addition by a double product formula.
    The coefficients are the two live target-label probabilities, not sampled
    text labels or post-success selection probabilities.
    """
    _require(
        len(probabilities) == 2 and len(constants) == 4,
        "Two probabilities and four pattern constants required",
    )
    first, second = probabilities
    return sum(
        weight * constant.detach()
        for weight, constant in zip(
            (
                (1 - first) * (1 - second),
                (1 - first) * second,
                first * (1 - second),
                first * second,
            ),
            constants,
        )
    )


def _text_rb_risk(model, replay, target, observer):
    logits = model.outputs(replay.terminal_state)["text"]
    probabilities = [
        value.softmax(-1).gather(1, target["text"][:, i : i + 1].long()).reshape(())
        for i, value in enumerate(logits)
    ]
    reference = replay.joint_log_probability.reshape(())
    constants, utility_constants = [], []
    with torch.no_grad():
        for first, second in (
            (False, False),
            (False, True),
            (True, False),
            (True, True),
        ):
            labels = target["text"].detach().clone().long()
            for i, correct in enumerate((first, second)):
                if not correct:
                    labels[:, i] = (labels[:, i] + 1) % CLASSES[i]
            utility = observer({**replay.readback, "text": labels})
            utility_constants.append(utility)
            constants.append(
                reference.new_tensor(
                    math.expm1(-GAMMA * (utility - replay.record["service_cost"]))
                    / GAMMA
                )
            )
    return _text_pattern_expectation(probabilities, constants), utility_constants


def _ce(returns):
    smallest = min(returns)
    shifted = math.fsum(
        math.exp(-GAMMA * (value - smallest)) for value in returns
    ) / len(returns)
    return smallest - math.log(shifted) / GAMMA


def sampled_service_loss(
    model, replays, targets, snapshot, *, estimator="score", anchor_weight=0.0
):
    """Return (live loss, statistics, detached risk values for later commit).

    Runtime receipts must bind snapshot before all requests. Caller order is:
    begin_update -> persist BASELINE -> all actual requests -> all replay rows
    -> loss -> complete optimizer step -> commit(snapshot, returned_values).
    A receipt verifies binding, not adversarial wall-clock chronology; the
    runner's frozen sequential protocol and logs establish that provenance.
    """
    _require(estimator in {"score", "text_rb"}, "Unknown sampled service estimator")
    _require(
        type(anchor_weight) in (int, float)
        and math.isfinite(anchor_weight)
        and anchor_weight >= 0.0,
        "A fixed nonnegative finite anchor weight is required",
    )
    try:
        receipt, observers, targets = _validate_batch(model, replays, targets, snapshot)
    except UnsupportedSampledLoss:
        raise
    except Exception as exc:
        raise UnsupportedSampledLoss(
            "Malformed/incomplete replay population; reject the entire batch"
        ) from exc
    trainable = next(
        (parameter for parameter in model.parameters() if parameter.requires_grad), None
    )
    _require(trainable is not None, "There are no trainable model parameters")
    zero = trainable.reshape(-1)[0] * 0.0
    losses, risk_values, actual_risks, anchor_values, patterns = [], [], [], [], []
    for replay, target, observer in zip(replays, targets, observers, strict=True):
        reference = replay.joint_log_probability.reshape(())
        baseline = reference.new_tensor(float(snapshot.mean))
        actual = math.expm1(-GAMMA * replay.record["service_only_return"]) / GAMMA
        actual_risks.append(actual)
        if estimator == "score":
            risk = reference.new_tensor(actual)
            loss = _score_surrogate(
                risk,
                replay.action_log_probability,
                replay.kernel_log_probability,
                replay.media_log_probability,
                replay.text_log_probability,
                baseline,
            )
            patterns.append(None)
        else:
            risk, utility_constants = _text_rb_risk(model, replay, target, observer)
            loss = _text_rb_surrogate(
                risk,
                replay.action_log_probability,
                replay.kernel_log_probability,
                replay.media_log_probability,
                baseline,
            )
            patterns.append(utility_constants)
        _scalar(risk, "Service risk estimator")
        risk_values.append(float(risk.detach()))
        if anchor_weight:
            anchor = supervised_loss(model, replay.terminal_state, target)
            _scalar(anchor, "Pre-emission supervised anchor")
            loss = loss + anchor_weight * _anchor_surrogate(
                anchor, replay.action_log_probability, replay.kernel_log_probability
            )
            anchor_values.append(float(anchor.detach()))
        else:
            anchor_values.append(0.0)
        losses.append(loss.reshape(()) + zero)
    loss = torch.stack(losses).mean()
    _scalar(loss, "Complete sampled service surrogate")
    actual_returns = [replay.record["service_only_return"] for replay in replays]
    actual_full_returns = [replay.record["net_return"] for replay in replays]
    count = len(replays)
    statistics = {
        "schema": PROFILE,
        "estimator": estimator,
        "gamma": GAMMA,
        "episodes": count,
        "objective": "ideal_registered_fault_free_service_return_entropic_moment",
        "resource_observation": "logical_zero",
        "actual_full_net_replaced": False,
        "historical_baseline": receipt,
        "baseline_information": "frozen_completed_prior_batches_before_every_request",
        "same_batch_or_future_baseline_used": False,
        "current_risk_population_count": count,
        "current_risk_population_mean_for_next_update_only": math.fsum(risk_values)
        / count,
        "mean_actual_sampled_service_risk": math.fsum(actual_risks) / count,
        "actual_service_ce": _ce(actual_returns),
        "actual_service_returns": actual_returns,
        "actual_full_net_ce_without_separate_audit_close": _ce(actual_full_returns),
        "actual_full_net_returns_unchanged": actual_full_returns,
        "audit_close_full_net_if_present": [
            replay.record.get("net_with_audit_close") for replay in replays
        ],
        "anchor_weight": float(anchor_weight),
        "mean_actual_anchor_objective": math.fsum(anchor_values) / count,
        "anchor_gradient": "direct_pre_emission_anchor_plus_actor_and_all_kernel_global_event_scores",
        "score_population": {
            "actions": sum(
                term["kind"] == "action"
                for replay in replays
                for term in replay.conditional_scores
            ),
            "kernel_layers": sum(
                term["kind"] == "kernel"
                for replay in replays
                for term in replay.conditional_scores
            ),
            "terminal_media": count,
            "terminal_text_scores": count if estimator == "score" else 0,
        },
        "text_rb_method": "four_registered_correctness_patterns_with_observed_media_fixed"
        if estimator == "text_rb"
        else None,
        "offline_counterfactual_utility_constants": patterns,
        "counterfactual_files_written": 0,
        "unsupported_failure_rows_filtered": 0,
        "ordinary_bridge_laws_are_distinct": True,
        "finite_precision_transport_is_exact": False,
        "actual_numerical_failure_law_gradient_certified": False,
        "complete_physical_objective_gradient_certified": False,
        "semantic_qualification": False,
        "source_sha256": {
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in (
                "sampled_action_cv_reference_learning_v1.py",
                "sampled_action_cv_reference_replay_v1.py",
                "sampled_action_cv_execution_v1.py",
                "predictable_baseline_v3.py",
                "model.py",
                "media.py",
            )
        },
    }
    return loss, statistics, tuple(risk_values)
