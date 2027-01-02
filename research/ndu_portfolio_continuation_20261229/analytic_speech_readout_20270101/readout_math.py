"""Masked, train-only readout fitting; no model, file or test-set access."""
import math
import numpy as np

RIDGES = (1e-6, 1e-3, 1.0, 1e3)
ATOL, RTOL = 2e-12, 2e-10


def finite(value):
    value = np.asarray(value, dtype=np.float64)
    if not np.isfinite(value).all():
        raise ValueError("finite FP64 array required")
    return value


def mask_for(target, lengths):
    target = finite(target)
    lengths = np.asarray(lengths)
    if (target.ndim != 2 or lengths.shape != (target.shape[0],)
            or lengths.dtype.kind not in "iu" or np.any(lengths <= 0)
            or np.any(lengths > target.shape[1]) or np.any(np.abs(target) > 1)):
        raise ValueError("bounded PCM and positive integer valid lengths")
    return np.arange(target.shape[1])[None, :] < lengths[:, None]


def losses(prediction, target, lengths):
    prediction = finite(prediction)
    mask = mask_for(target, lengths)
    if prediction.shape != target.shape or np.any(np.abs(prediction) > 1):
        raise ValueError("same-shaped bounded output")
    return np.sum((prediction-target)**2 * mask, axis=1) / lengths


def gain_fit(prediction, target, lengths):
    mask = mask_for(target, lengths)
    weight = mask / np.asarray(lengths)[:, None] / len(lengths)
    a = float(np.sum(weight * prediction**2))
    b = float(np.sum(weight * prediction * target))
    c = float(np.sum(weight * target**2))
    gain = min(1.0, max(0.0, b/a)) if a > 0 else 0.0
    return dict(gain=gain, quadratic_A=a, cross_B=b, silence_C=c,
                fitted_training_mse=a*gain*gain-2*b*gain+c,
                original_training_mse=a-2*b+c,
                uncentered_alignment=b/math.sqrt(a*c) if a*c > 0 else None)


def fit_heads(hidden, target, lengths, work=None):
    hidden, target = finite(hidden), finite(target)
    mask = mask_for(target, lengths)
    if hidden.ndim != 2 or hidden.shape[0] != target.shape[0]:
        raise ValueError("one hidden row per actual PCM input")
    mean, scale = hidden.mean(0), np.maximum(hidden.std(0), 1e-6)
    x = np.column_stack(((hidden-mean)/scale, np.ones(len(hidden))))
    clipped = np.clip(target, -1+2**-15, 1-2**-15)
    transformed = np.arctanh(clipped)
    patterns, inverse = np.unique(mask.T, axis=0, return_inverse=True)
    row_weight = target.shape[1] / np.asarray(lengths) / len(lengths)
    weights, records = [], []
    for ridge in RIDGES:
        b = np.zeros((x.shape[1], target.shape[1]), dtype=np.float64)
        worst_residual, groups = 0.0, 0
        for index, active in enumerate(patterns):
            columns = np.flatnonzero(inverse == index)
            if work is not None:
                work("ridge.solve.begin", dict(ridge=ridge, group=index,
                    dimension=x.shape[1], rows=len(x), columns=len(columns)))
            w = row_weight * active
            gram = x.T @ (w[:, None]*x) + ridge*np.eye(x.shape[1])
            rhs = x.T @ (w[:, None]*transformed[:, columns])
            solution = np.linalg.solve(gram, rhs)
            denominator = (np.linalg.norm(gram, ord=np.inf)
                           * np.linalg.norm(solution, ord=np.inf)
                           + np.linalg.norm(rhs, ord=np.inf) + 1e-300)
            residual = float(np.linalg.norm(gram@solution-rhs, ord=np.inf)/denominator)
            worst_residual = max(worst_residual, residual)
            b[:, columns] = solution
            groups += 1
            if work is not None:
                work("ridge.solve.end", dict(ridge=ridge, group=index, residual=residual))
        weight = (b[:-1]/scale[:, None]).T
        if work is not None:
            work("ridge.fold.begin", dict(ridge=ridge, rows=weight.shape[1], columns=weight.shape[0]))
        bias = b[-1] - mean @ weight.T
        if worst_residual > 1e-10:
            raise ArithmeticError("ridge normal-equation residual exceeds fixed tolerance")
        finite(weight); finite(bias)
        weights.append((weight, bias))
        records.append(dict(ridge=ridge, mask_groups=groups,
                            maximum_scaled_normal_residual=worst_residual))
    singular = np.linalg.svd(hidden-hidden.mean(0), compute_uv=False)
    return weights, dict(ridges=records, standard_deviation_floor=1e-6,
        hidden_centered_singular_values=singular.tolist(),
        hidden_standard_deviation=hidden.std(0).tolist(),
        clipped_valid_target_samples=int(np.sum(mask & (target != clipped))),
        solved_dimension=x.shape[1], penalty_includes_intercept=True,
        transformed_target_surrogate=True)


def predict(hidden, parameters):
    weight, bias = parameters
    return np.tanh(finite(hidden) @ weight.T + bias)


def common_value(image_losses, speech_losses):
    y = np.concatenate((-.25-finite(image_losses), -.25-.5*finite(speech_losses)))
    if y.shape != (128,) or np.any(y < -4) or np.any(y > 0):
        raise ValueError("original uniform 128-atom task-mixture support")
    mean, variance = float(y.mean()), float(y.var())
    rhs = mean-.1*(math.sqrt(1+variance)-1)
    lo, hi = -4.0, 0.0
    for _ in range(80):
        mid = (lo+hi)/2
        if 1.02*mid + .005*math.log(math.cosh(mid)) < rhs:
            lo = mid
        else:
            hi = mid
    u = (lo+hi)/2
    return dict(value=u, rhs=rhs, mean=mean, variance=variance,
                root_absolute_residual=abs(1.02*u+.005*math.log(math.cosh(u))-rhs))


def retained(candidate, ceiling):
    return candidate <= ceiling + ATOL + RTOL*abs(ceiling)


def choose(rows):
    eligible = [r for r in rows if r["train_retained"] and r["validation_retained"]]
    if not eligible:
        return None
    return min(eligible, key=lambda r: (-r["validation"]["common_ndu"]["value"], r["name"]))["name"]
