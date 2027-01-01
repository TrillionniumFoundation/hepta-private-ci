"""Proper categorical residual readout on a frozen feature field.

The baseline is an offset: W=0 preserves it. This module never differentiates
the feature producer or treats a regression target as categorical logits.
Numerical diagnostics are float64 observations, not outward error bounds.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class FitConfig:
    regularization: float = 0.01
    steps: int = 128
    backtracks: int = 8
    block_rows: int = 256
    gradient_stop: float = 1e-8


class ReadoutError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise ReadoutError(code)


def configuration(config):
    require(type(config) is FitConfig, "CONFIG_TYPE")
    require(type(config.regularization) in (int, float)
            and math.isfinite(config.regularization)
            and 1e-4 <= config.regularization <= 1, "POSITIVE_REGULARIZATION")
    for key, maximum in (("steps", 128), ("backtracks", 8), ("block_rows", 256)):
        value = getattr(config, key)
        require(type(value) is int and 1 <= value <= maximum, "FINITE_" + key.upper())
    require(type(config.gradient_stop) in (int, float)
            and math.isfinite(config.gradient_stop)
            and 0 <= config.gradient_stop <= 1e-4, "GRADIENT_STOP")


def data_contract(features, baseline_logits, labels=None):
    for value in (features, baseline_logits):
        require(type(value) is np.ndarray and value.dtype == np.float64
                and value.ndim == 2, "FINITE_F64_MATRIX")
    n, d = features.shape
    require(1 <= n <= 16384 and 1 <= d <= 64
            and baseline_logits.shape[0] == n
            and 2 <= baseline_logits.shape[1] <= 256, "DATA_SHAPE")
    require(bool(np.isfinite(features).all())
            and bool(np.isfinite(baseline_logits).all()), "NONFINITE_DATA")
    require(float(np.max(np.abs(features))) <= 1e4
            and float(np.max(np.abs(baseline_logits))) <= 1e4, "DATA_MAGNITUDE")
    if labels is not None:
        require(type(labels) is np.ndarray and labels.dtype == np.int64
                and labels.shape == (n,), "LABEL_SHAPE")
        require(bool(((labels >= 0) & (labels < baseline_logits.shape[1])).all()),
                "LABEL_RANGE")
    return n, d, baseline_logits.shape[1]


def weights_contract(weights, classes, features):
    require(type(weights) is np.ndarray and weights.dtype == np.float64
            and weights.shape == (classes, features)
            and bool(np.isfinite(weights).all()), "WEIGHT_SHAPE_OR_FINITE")
    require(float(np.max(np.abs(weights))) <= 1e6, "WEIGHT_MAGNITUDE")


def empty_work():
    return dict(objective_attempts=0, objective_completions=0,
                gradient_attempts=0, gradient_completions=0,
                score_blocks_attempted=0, score_blocks_completed=0,
                gradient_blocks_attempted=0, gradient_blocks_completed=0,
                dense_mac_reserved=0, dense_mac_completed=0,
                dense_call_failed_partial_work_unknown=False)


def work_contract(work, *, fresh=False):
    template = empty_work()
    require(type(work) is dict and set(work) == set(template), "WORK_SHAPE")
    for key, initial in template.items():
        value = work[key]
        if type(initial) is bool:
            require(type(value) is bool, "WORK_FLAG")
        else:
            require(type(value) is int and value >= 0, "WORK_COUNTER")
        if fresh:
            require(value == initial, "WORK_NOT_FRESH")
    for completed, attempted in (("objective_completions", "objective_attempts"),
                                 ("gradient_completions", "gradient_attempts"),
                                 ("score_blocks_completed", "score_blocks_attempted"),
                                 ("gradient_blocks_completed", "gradient_blocks_attempted"),
                                 ("dense_mac_completed", "dense_mac_reserved")):
        require(work[completed] <= work[attempted], "WORK_ORDER")


def matmul(left, right, work, kind):
    rows, inner, columns = left.shape[0], left.shape[1], right.shape[1]
    count = rows * inner * columns
    work[kind + "_blocks_attempted"] += 1
    work["dense_mac_reserved"] += count
    try:
        value = left @ right
    except BaseException:
        work["dense_call_failed_partial_work_unknown"] = True
        raise
    work[kind + "_blocks_completed"] += 1
    work["dense_mac_completed"] += count
    return value


def objective(features, base, labels, weights, config, checkpoint, work, gradient):
    n, d = features.shape
    c = base.shape[1]
    work["objective_attempts"] += 1
    if gradient:
        work["gradient_attempts"] += 1
    loss = 0.0
    grad = np.zeros((c, d), dtype=np.float64) if gradient else None
    for start in range(0, n, config.block_rows):
        checkpoint()
        stop = min(n, start + config.block_rows)
        x, y = features[start:stop], labels[start:stop]
        scores = matmul(x, weights.T, work, "score")
        scores += base[start:stop]
        maximum = scores.max(axis=1, keepdims=True)
        shifted = scores - maximum
        exponentials = np.exp(shifted)
        normalizer = exponentials.sum(axis=1, keepdims=True)
        losses = np.log(normalizer[:, 0]) - shifted[np.arange(stop-start), y]
        require(bool(np.isfinite(losses).all()), "NONFINITE_LOSS")
        loss += float(losses.sum())
        if gradient:
            residual = exponentials / normalizer
            residual[np.arange(stop-start), y] -= 1
            grad += matmul(residual.T, x, work, "gradient")
    penalty = .5 * config.regularization * float(np.einsum("ij,ij->", weights, weights))
    value = loss / n + penalty
    require(math.isfinite(value), "NONFINITE_OBJECTIVE")
    if gradient:
        grad = grad / n + config.regularization * weights
        # Orthogonal projection onto the zero class-mean gauge subspace.
        grad -= grad.mean(axis=0, keepdims=True)
        require(bool(np.isfinite(grad).all()), "NONFINITE_GRADIENT")
        work["gradient_completions"] += 1
    work["objective_completions"] += 1
    checkpoint()
    return value, grad


def fit(features, baseline_logits, labels, *, config, record, retain_weights, checkpoint, work):
    """Hooks must preserve events/weights durably and use one external deadline.

    The caller owns the fresh mutable work ledger and must retain it on every
    exit, including exceptions. Only training arrays are accepted here. A caller
    may later select using declared validation data; fitting does not guarantee
    held-out performance.
    """
    work_contract(work, fresh=True)
    configuration(config)
    n, d, c = data_contract(features, baseline_logits, labels)
    require(callable(record) and callable(retain_weights) and callable(checkpoint),
            "DURABLE_HOOKS")
    checkpoint()
    weights = np.zeros((c, d), dtype=np.float64)
    retain_weights(0, weights.copy())
    # A conservative real-arithmetic smoothness bound; the computed value is
    # only an initial step proposal. Every actual step checks numerical descent.
    bound = config.regularization + .5 * float(np.einsum("ij,ij->", features, features)) / n
    require(math.isfinite(bound) and bound > 0, "STEP_BOUND")
    step = 1.0 / bound
    accepted, reason, last_value, final_grad = 0, "ITERATION_BUDGET", None, None
    baseline_value = None
    for iteration in range(config.steps):
        checkpoint()
        value, grad = objective(features, baseline_logits, labels, weights,
                                config, checkpoint, work, True)
        if baseline_value is None:
            baseline_value = value
        last_value, final_grad = value, grad
        squared = float(np.einsum("ij,ij->", grad, grad))
        require(math.isfinite(squared), "NONFINITE_GRADIENT_NORM")
        record(dict(event="gradient", iteration=iteration, objective=value,
                    squared_gradient=squared,
                    gradient_gap_diagnostic=squared/(2*config.regularization),
                    floating_gradient_error_bound=None, work=dict(work)))
        if math.sqrt(squared) <= config.gradient_stop:
            reason = "FLOATING_STATIONARITY_STOP"
            break
        accepted_this_step = False
        for trial in range(config.backtracks):
            checkpoint()
            candidate = weights - step * grad
            candidate -= candidate.mean(axis=0, keepdims=True)
            weights_contract(candidate, c, d)
            trial_value, _ = objective(features, baseline_logits, labels, candidate,
                                      config, checkpoint, work, False)
            threshold = value - .5 * step * squared
            passes = trial_value <= threshold
            record(dict(event="trial", iteration=iteration, trial=trial,
                        step=step, objective=trial_value, threshold=threshold,
                        descent_passed=bool(passes), work=dict(work)))
            if passes:
                retain_weights(accepted + 1, candidate.copy())
                weights = candidate
                accepted += 1
                last_value = trial_value
                final_grad = None
                accepted_this_step = True
                record(dict(event="update_saved", accepted_updates=accepted,
                            iteration=iteration, objective=trial_value, work=dict(work)))
                break
            step *= .5
        if not accepted_this_step:
            reason = "FINITE_DESCENT_SEARCH_EXHAUSTED"
            break
    # Evaluate the gradient at the returned point, never reuse a previous-point
    # gradient as an optimality diagnostic.
    if final_grad is None:
        last_value, final_grad = objective(features, baseline_logits, labels, weights,
                                          config, checkpoint, work, True)
    squared = float(np.einsum("ij,ij->", final_grad, final_grad))
    record(dict(event="completed", accepted_updates=accepted, stop_reason=reason,
                objective=last_value, baseline_objective=baseline_value,
                gradient_gap_diagnostic=squared/(2*config.regularization),
                strict_real_optimality_gap=None, work=dict(work)))
    checkpoint()
    result = weights.copy()
    result.setflags(write=False)
    return dict(schema="hcsn.proper-categorical-residual-readout.v1",
                weights=result, accepted_updates=accepted, stop_reason=reason,
                objective=last_value, baseline_objective=baseline_value,
                baseline_is_zero_residual=True, regularization=config.regularization,
                gradient_gap_diagnostic=squared/(2*config.regularization),
                strict_real_optimality_gap=None, calibration_error_bound=None,
                work=dict(work), feature_producer_gradient_calls=0)


def probabilities(features, baseline_logits, weights, *, work, checkpoint):
    work_contract(work)
    require(callable(checkpoint), "DEADLINE_HOOK")
    _, d, c = data_contract(features, baseline_logits)
    weights_contract(weights, c, d)
    checkpoint()
    logits = matmul(features, weights.T, work, "score") + baseline_logits
    logits -= logits.max(axis=1, keepdims=True)
    values = np.exp(logits)
    values /= values.sum(axis=1, keepdims=True)
    require(bool(np.isfinite(values).all()) and bool((values > 0).all()),
            "PROBABILITY_UNDERFLOW_OR_NONFINITE")
    checkpoint()
    values.setflags(write=False)
    return values

