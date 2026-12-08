# Explicit independent action-CV/logmass owner; inherited source remains byte exact.
"""Raw-emission control variate for the existing delivered service objective.

The smooth pre-codec value is only a gradient control variate. The actual
PNG/WAV/GIF/text observer and its finite-precision correctness-pattern values
are retained. Prefix action/global-H scores always use the canonical value.
This is a separate first-order experimental estimator, not a change to v3.
"""

import hashlib
import math
from pathlib import Path

import torch

from .contract import digest
from .model import EMISSION_SIGMA, SHAPES, supervised_loss, tensor_digest
from .sampled_action_cv_execution_v1 import model_execution_snapshot
from .sampled_action_cv_reference_learning_v1 import (
    GAMMA,
    _anchor_surrogate,
    _ce,
    _require,
    _scalar,
    _text_rb_risk,
    _text_rb_surrogate,
    _validate_batch,
)


PROFILE = "hepta.action-cv-logmass.reference-media-control-variate.v1"


def media_cv_surrogate(
    risk, action, kernel, media, baseline, fixed, linked, coefficient
):
    """Fixed lambda, with a predictable media baseline (1-lambda)*baseline.

    At lambda=1 the Gaussian LR coefficient is risk minus the smooth proxy;
    leaving the old risk baseline in that residual would add avoidable noise.
    At lambda=0 the exact original text-RB graph is returned as a control.
    """
    if type(coefficient) not in (int, float) or not math.isfinite(coefficient):
        raise ValueError("Use a fixed finite control-variate coefficient")
    if coefficient == 0:
        return _text_rb_surrogate(risk, action, kernel, media, baseline)
    residual = risk - coefficient * fixed - (1.0 - coefficient) * baseline
    return (
        risk
        - coefficient * fixed
        + coefficient * linked
        + (risk - baseline).detach() * (action + kernel)
        + residual.detach() * media
    )


def smooth_media_risk(media, probabilities, target, service_cost):
    """A differentiable proxy, never reported as the actual delivered risk."""
    _require(
        type(media) is dict and set(media) == set(SHAPES),
        "The proxy requires every registered continuous media modality",
    )
    errors = []
    for name, shape in SHAPES.items():
        value = media[name]
        _require(
            torch.is_tensor(value)
            and value.device.type == "cpu"
            and value.dtype == torch.float64
            and value.shape == (1, *shape)
            and bool(torch.isfinite(value).all()),
            "Proxy media changed shape, device, precision or finite domain",
        )
        fixed_target = target[name].detach().to(dtype=torch.float64)
        _require(
            fixed_target.shape == value.shape
            and bool(torch.isfinite(fixed_target).all()),
            "Proxy target changed shape or finite domain",
        )
        errors.append((value - fixed_target).square().flatten(1).mean(1).reshape(()))
    quality = 0.65 * torch.exp(-4.0 * torch.stack(errors).sum())
    first, second = probabilities
    weights = (
        (1 - first) * (1 - second),
        (1 - first) * second,
        first * (1 - second),
        first * second,
    )
    # These constants are deliberately live: detaching the media-dependent
    # proxy would delete the compensating Gaussian transport derivative.
    values = [
        torch.expm1(-GAMMA * (quality + 0.175 * count - service_cost)) / GAMMA
        for count in (0, 1, 1, 2)
    ]
    return sum(weight * value for weight, value in zip(weights, values, strict=True))


def replay_emission_proxy(model, replay, target):
    """Reconstruct the exact already-owned draw; no new episode or codec write."""
    record = replay.record
    rng = torch.Generator(device="cpu").manual_seed(record["seeds"]["emission"])
    _require(
        tensor_digest(rng.get_state()) == record["initial_rng_sha256"]["emission"],
        "Initial emission stream differs from the original actual request",
    )
    sampled, linked, log_probability = model.sample(replay.terminal_state, rng)
    _require(
        tensor_digest(sampled) == record["emitted_sample_sha256"],
        "Control-variate replay changed the actual terminal emission draw",
    )
    _require(
        tensor_digest(rng.get_state()) == record["final_rng_sha256"]["emission"],
        "Control-variate replay consumed a different emission stream",
    )
    _require(
        torch.allclose(
            log_probability.sum().detach(),
            (replay.media_log_probability + replay.text_log_probability).detach(),
            atol=1e-10,
            rtol=0,
        ),
        "Original full raw emission score differs",
    )
    raw = model.outputs(replay.terminal_state)
    probabilities = [
        logits.softmax(-1).gather(1, target["text"][:, i : i + 1].long()).reshape(())
        for i, logits in enumerate(raw["text"])
    ]
    fixed = smooth_media_risk(
        {name: sampled[name] for name in SHAPES},
        probabilities,
        target,
        record["service_cost"],
    )
    pathwise = smooth_media_risk(
        {name: linked[name] for name in SHAPES},
        probabilities,
        target,
        record["service_cost"],
    )
    difference = float((pathwise - fixed).detach())
    _require(
        math.isfinite(difference) and abs(difference) <= 1e-12,
        "Original scalar proxy transport discrepancy exceeds its fixed numerical bound",
    )
    pathwise = fixed.detach() + (pathwise - pathwise.detach())
    _require(
        torch.equal(fixed.detach(), pathwise.detach()),
        "Proxy forward-value binding failed",
    )
    return fixed, pathwise, difference


def sampled_service_cv_loss(
    model, replays, targets, snapshot, *, coefficient=1.0, anchor_weight=0.0
):
    """A new estimator of the same registered ideal service moment.

    Differentiation is first order. The mathematical identity assumes the
    declared continuous raw Gaussian law and valid derivative/integral
    exchange. No finite-precision transport, fault-law, hardware-cost, or
    variance-dominance theorem is asserted by this implementation.
    """
    _require(
        type(coefficient) in (int, float) and math.isfinite(coefficient),
        "The coefficient must be frozen before this diagnostic or update",
    )
    _require(
        type(anchor_weight) in (int, float)
        and math.isfinite(anchor_weight)
        and anchor_weight >= 0,
        "Anchor weight must be fixed, finite and nonnegative",
    )
    _require(
        type(EMISSION_SIGMA) is float and EMISSION_SIGMA == 0.035,
        "This transport identity requires the registered fixed emission sigma",
    )
    receipt, observers, owned_targets = _validate_batch(
        model, replays, targets, snapshot
    )
    before = digest(model_execution_snapshot(model))
    trainable = next(
        (parameter for parameter in model.parameters() if parameter.requires_grad), None
    )
    _require(trainable is not None, "There are no trainable model parameters")
    zero = trainable.reshape(-1)[0] * 0.0
    losses, risks, proxies, residuals, patterns, emission_checks, anchors = (
        [],
        [],
        [],
        [],
        [],
        [],
        [],
    )
    for replay, target, observer in zip(replays, owned_targets, observers, strict=True):
        risk, utility_constants = _text_rb_risk(model, replay, target, observer)
        fixed, linked, original_proxy_difference = replay_emission_proxy(
            model, replay, target
        )
        baseline = risk.new_tensor(float(snapshot.mean))
        loss = media_cv_surrogate(
            risk,
            replay.action_log_probability,
            replay.kernel_log_probability,
            replay.media_log_probability,
            baseline,
            fixed,
            linked,
            coefficient,
        )
        anchor = supervised_loss(model, replay.terminal_state, target)
        _scalar(anchor, "Original pre-emission supervised anchor")
        if anchor_weight:
            loss = loss + anchor_weight * _anchor_surrogate(
                anchor, replay.action_log_probability, replay.kernel_log_probability
            )
        for value, label in (
            (risk, "Delivered text-RB risk"),
            (fixed, "Fixed proxy"),
            (linked, "Transported proxy"),
            (loss, "Complete CV surrogate"),
        ):
            _scalar(value, label)
        losses.append(loss.reshape(()) + zero)
        risks.append(float(risk.detach()))
        proxies.append(float(fixed.detach()))
        residuals.append(float((risk - fixed).detach()))
        patterns.append(utility_constants)
        anchors.append(float(anchor.detach()))
        emission_checks.append(
            {
                "emitted_sample_sha256": replay.record["emitted_sample_sha256"],
                "final_rng_sha256": replay.record["final_rng_sha256"]["emission"],
                "fixed_and_pathwise_values_equal": True,
                "original_linked_minus_fixed_proxy": original_proxy_difference,
                "predeclared_scalar_proxy_discrepancy_bound": 1e-12,
                "linked_derivative_preserved_with_fixed_forward_value": True,
            }
        )
    loss = torch.stack(losses).mean()
    _scalar(loss, "Whole-batch media-CV surrogate")
    _require(
        digest(model_execution_snapshot(model)) == before,
        "Constructing the control variate changed model parameters or execution",
    )
    returns = [replay.record["service_only_return"] for replay in replays]
    statistics = {
        "schema": PROFILE,
        "estimator": "text_rb_raw_media_cv",
        "gamma": GAMMA,
        "episodes": len(replays),
        "coefficient": float(coefficient),
        "objective": "same_ideal_registered_fault_free_service_return_entropic_moment",
        "historical_baseline": receipt,
        "prefix_score_coefficient": "canonical_text_RB_risk_minus_frozen_prior_baseline",
        "media_score_coefficient": "canonical_risk_minus_lambda_fixed_proxy_minus_(1-lambda)_prior_baseline",
        "proxy_is_not_substituted_for_actual_objective": True,
        "canonical_text_rb_risks": risks,
        "smooth_proxy_values": proxies,
        "canonical_minus_proxy_values": residuals,
        "current_risk_population_mean_for_next_update_only": math.fsum(risks)
        / len(risks),
        "actual_service_returns": returns,
        "actual_service_ce": _ce(returns),
        "mean_actual_anchor_objective": math.fsum(anchors) / len(anchors),
        "anchor_weight": float(anchor_weight),
        "actual_full_net_replaced": False,
        "offline_counterfactual_utility_constants": patterns,
        "emission_identity_checks": emission_checks,
        "new_scientific_episodes": 0,
        "counterfactual_files_written": 0,
        "first_order_only": True,
        "finite_precision_exactness_or_variance_dominance_claimed": False,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    return loss, statistics, tuple(risks)
