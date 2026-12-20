"""Frozen scalar calibration and an ordinary 26-coordinate replay baseline."""

import numpy as np


def charge(meter, scope, **counts):
    for name, value in counts.items():
        key = scope + "_" + name
        meter[key] = meter.get(key, 0) + int(value)


def checked(margin, labels):
    margin, labels = np.asarray(margin, dtype=np.float64), np.asarray(labels)
    if (
        margin.ndim != 1
        or len(margin) == 0
        or labels.shape != margin.shape
        or not np.isfinite(margin).all()
        or not np.isin(labels, [0, 1]).all()
    ):
        raise ValueError("finite margins and binary labels required")
    return margin, labels


def nonnegative_mean(values, meter, scope):
    scale, n = float(np.max(values)), len(values)
    charge(meter, scope, scalar_max_comparisons=n - 1)
    if scale == 0:
        return 0.0
    result = (float(np.sum(values / scale)) / n) * scale
    charge(
        meter,
        scope,
        scalar_divisions=n + 1,
        scalar_additions=n - 1,
        scalar_multiplications=1,
    )
    return result


def probability(margin, meter, scope):
    result = np.exp(-np.logaddexp(0.0, -margin))
    charge(
        meter,
        scope,
        sigmoid_rows=len(margin),
        logaddexp_evaluations=len(margin),
        exp_evaluations=len(margin),
        scalar_negations=2 * len(margin),
    )
    return result


def bce(margin, labels, meter, scope):
    margin, labels = checked(margin, labels)
    values = np.logaddexp(0.0, np.where(labels == 1, -margin, margin))
    charge(
        meter,
        scope,
        bce_rows=len(margin),
        scalar_negations=len(margin),
        logaddexp_evaluations=len(margin),
        scalar_comparisons=len(margin),
    )
    return nonnegative_mean(values, meter, scope)


def metrics(margin, labels, meter, scope):
    margin, labels = checked(margin, labels)
    nll = bce(margin, labels, meter, scope)
    p = probability(margin, meter, scope)
    error = nonnegative_mean(((margin > 0) != labels).astype(float), meter, scope)
    brier = nonnegative_mean((p - labels) ** 2, meter, scope)
    charge(
        meter,
        scope,
        metric_rows=len(margin),
        scalar_comparisons=2 * len(margin),
        scalar_subtractions=len(margin),
        scalar_multiplications=len(margin),
    )
    return {"nll": nll, "error": error, "brier": brier}


def features(episodes, meter, scope):
    episodes = np.asarray(episodes, dtype=np.float64)
    if (
        episodes.ndim != 3
        or episodes.shape[1:] != (6, 5)
        or len(episodes) == 0
        or not np.isfinite(episodes).all()
    ):
        raise ValueError("the frozen 6-event / 5-coordinate observation is required")
    context = episodes[:, 0, 2:]
    task = np.argmax(context, axis=1)
    if (
        not np.array_equal(context, np.eye(3)[task])
        or np.any(task > 1)
        or not np.array_equal(
            episodes[:, :, 2:], np.broadcast_to(context[:, None], (len(episodes), 6, 3))
        )
    ):
        raise ValueError("only the two original public constant contexts are admitted")
    block = np.concatenate(
        (np.ones((len(episodes), 1)), episodes[:, :, :2].reshape(-1, 12)), axis=1
    )
    result = np.zeros((len(episodes), 26))
    result[np.arange(len(result))[:, None], task[:, None] * 13 + np.arange(13)] = block
    charge(
        meter,
        scope,
        feature_rows=len(result),
        feature_output_slots=result.size,
        feature_block_copies=block.size,
        feature_zero_initializations=result.size,
    )
    return result


def linear_margin(x, beta, meter, scope):
    result = x @ beta
    charge(
        meter, scope, dense_mac=x.size, linear_forward_calls=1, prediction_rows=len(x)
    )
    if not np.isfinite(result).all():
        raise ValueError("nonfinite linear prediction")
    return result


def linear_objective_gradient(x, labels, beta, regularization, meter, scope):
    margin = linear_margin(x, beta, meter, scope)
    p = probability(margin, meter, scope)
    gradient = (x.T @ (p - labels)) / len(x) + regularization * beta
    charge(
        meter,
        scope,
        dense_mac=x.size,
        linear_gradient_calls=1,
        scalar_subtractions=len(x),
        scalar_divisions=len(beta),
        scalar_multiplications=len(beta),
        scalar_additions=len(beta),
    )
    penalty = 0.5 * regularization * float(beta @ beta)
    charge(
        meter,
        scope,
        dense_mac=len(beta),
        l2_penalty_calls=1,
        scalar_multiplications=2,
        scalar_additions=1,
    )
    return bce(margin, labels, meter, scope) + penalty, gradient


def fit_linear(episodes, labels, specification, meter):
    x = features(episodes, meter, "replay_training")
    _, labels = checked(np.zeros(len(x)), labels)
    reg, steps = specification["l2_lambda"], specification["full_batch_updates"]
    if not np.isfinite(reg) or reg <= 0 or type(steps) is not int or steps < 1:
        raise ValueError("positive fixed regularization and update count required")
    bound = float(np.sum(x * x)) / (4 * len(x)) + reg
    rate = 1 / bound
    charge(
        meter,
        "replay_training",
        scalar_multiplications=x.size + 1,
        scalar_additions=x.size,
        scalar_divisions=2,
        step_bound_evaluations=1,
    )
    if not np.isfinite(rate) or rate <= 0:
        raise ValueError("nonfinite trace-bound step size")
    beta, history = np.zeros(26), []
    for _ in range(steps):
        loss, gradient = linear_objective_gradient(
            x, labels, beta, reg, meter, "replay_training"
        )
        history.append(loss)
        beta = beta - rate * gradient
        charge(
            meter,
            "replay_training",
            parameter_updates=len(beta),
            scalar_multiplications=len(beta),
            scalar_subtractions=len(beta),
            optimizer_steps=1,
            optimizer_row_visits=len(x),
        )
        if not np.isfinite(beta).all():
            raise ValueError("nonfinite replay baseline update")
    loss, gradient = linear_objective_gradient(
        x, labels, beta, reg, meter, "replay_training"
    )
    norm2 = float(gradient @ gradient)
    charge(meter, "replay_training", dense_mac=len(beta), gradient_norm_checks=1)
    return beta, {
        "initial_objective": history[0],
        "final_objective": loss,
        "objective_before_each_update": history,
        "final_gradient_norm_squared": norm2,
        "lipschitz_upper_bound": bound,
        "learning_rate": rate,
        "updates": steps,
        "rows": len(x),
        "parameters": len(beta),
    }


def fit_alpha(margin, labels, maximum_iterations, meter, scope):
    margin, labels = checked(margin, labels)
    if type(maximum_iterations) is not int or not 1 <= maximum_iterations <= 64:
        raise ValueError("bounded predeclared bisection count required")
    n, scale = len(margin), float(np.max(np.abs(margin)))
    charge(meter, scope, scalar_abs=n, scalar_max_comparisons=n - 1)
    trace, iterations, lo, hi = [], 0, 0.0, 1.0
    if scale:
        signed = np.where(labels == 1, margin, -margin)
        normalized = signed / scale
        charge(
            meter, scope, scalar_negations=n, scalar_divisions=n, scalar_comparisons=n
        )

        def derivative(alpha):
            probability_wrong = np.exp(-np.logaddexp(0.0, alpha * signed))
            value = -float(normalized @ probability_wrong) / n
            charge(
                meter,
                scope,
                dense_mac=n,
                derivative_calls=1,
                scalar_multiplications=n,
                scalar_negations=n + 1,
                logaddexp_evaluations=n,
                exp_evaluations=n,
                scalar_divisions=1,
            )
            trace.append({"alpha": alpha, "normalized_derivative": value})
            return value

        d0, d1 = derivative(0.0), derivative(1.0)
        if d0 >= 0:
            hi, location = 0.0, "lower_boundary"
        elif d1 <= 0:
            lo, location = 1.0, "upper_boundary"
        else:
            location = "interior"
            for _ in range(maximum_iterations):
                mid = (lo + hi) / 2
                charge(meter, scope, scalar_additions=1, scalar_divisions=1)
                if mid == lo or mid == hi:
                    break
                value = derivative(mid)
                iterations += 1
                if value == 0:
                    lo = hi = mid
                    break
                if value < 0:
                    lo = mid
                else:
                    hi = mid
    else:
        hi, location = 0.0, "all_zero_margins"
    candidates = {}
    for alpha in sorted({0.0, 1.0, lo, hi}):
        scaled = alpha * margin
        charge(meter, scope, scalar_multiplications=n, candidate_loss_calls=1)
        candidates[alpha] = bce(scaled, labels, meter, scope)
    selected = min(candidates, key=lambda a: (candidates[a], a))
    return {
        "alpha": selected,
        "normalized_derivative_scale": scale,
        "bisection_iterations": iterations,
        "bracket": [lo, hi],
        "location": location,
        "search_trace": trace,
        "candidate_losses": [
            {"alpha": a, "nll": value} for a, value in candidates.items()
        ],
        "calibration_nll": candidates[selected],
        "raw_nll": candidates[1.0],
        "uniform_nll": candidates[0.0],
        "scope": "numerical calibration minimum with explicit uniform candidate; no test-risk or adoption guarantee",
    }


def ece(margin, labels, bins, meter, scope):
    margin, labels = checked(margin, labels)
    if bins != 10:
        raise ValueError("the frozen confidence ECE uses ten equal-width bins")
    p = probability(margin, meter, scope)
    confidence = np.maximum(p, 1 - p)
    correct = ((margin > 0) == labels).astype(float)
    indexes = np.minimum((confidence * bins).astype(int), bins - 1)
    charge(
        meter,
        scope,
        scalar_subtractions=len(p),
        scalar_multiplications=len(p),
        scalar_comparisons=4 * len(p),
        bin_index_casts=len(p),
        ece_rows=len(p),
        ece_binning_calls=1,
    )
    total, rows = 0.0, []
    for index in range(bins):
        mask = indexes == index
        count = int(np.count_nonzero(mask))
        charge(
            meter,
            scope,
            scalar_comparisons=len(p),
            boolean_count_reductions=1,
            boolean_count_rows=len(p),
        )
        if count:
            conf, accuracy = (
                float(np.mean(confidence[mask])),
                float(np.mean(correct[mask])),
            )
            contribution = count / len(p) * abs(conf - accuracy)
            total += contribution
            charge(
                meter,
                scope,
                scalar_additions=2 * (count - 1) + 1,
                scalar_divisions=3,
                scalar_subtractions=1,
                scalar_abs=1,
                scalar_multiplications=1,
            )
            rows.append(
                {"bin": index, "rows": count, "confidence": conf, "accuracy": accuracy}
            )
    return {
        "ece": total,
        "bins": rows,
        "rows": len(p),
        "tie_rule": "class zero at zero margin",
    }
