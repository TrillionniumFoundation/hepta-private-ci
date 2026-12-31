"""Direct, bounded last-layer proposals on a frozen feature matrix."""
import math
import time

import torch


def weights_and_target(target, lengths):
    mask = torch.arange(target.shape[1])[None, :] < lengths[:, None]
    weights = mask.double() / lengths[:, None] / target.shape[0]
    clipped = target.clamp(-1. + 2.**-15, 1. - 2.**-15)
    return weights, torch.atanh(clipped), int(((target != clipped) & mask).sum())


def finite(*values):
    if any(not bool(torch.isfinite(value).all()) for value in values):
        raise ArithmeticError("nonfinite scientific input or candidate")


def prepare(x, theta, target, lengths, bias_only=False, alpha_override=None):
    started = time.perf_counter()
    finite(x, theta, target, lengths)
    weights, transformed, clipped = weights_and_target(target, lengths)
    residual = transformed - x @ theta
    features = x[:, -1:] if bias_only else x
    patterns, inverse = torch.unique(weights.T, dim=0, return_inverse=True)
    groups, traces = [], 0.
    for index, pattern in enumerate(patterns):
        columns = torch.nonzero(inverse == index).flatten()
        gram = features.T @ (pattern[:, None] * features)
        rhs = features.T @ (pattern[:, None] * residual[:, columns])
        eigenvalues, vectors = torch.linalg.eigh(gram)
        if float(eigenvalues.min()) < -1e-10 * max(1., float(eigenvalues.max())):
            raise ArithmeticError("Gram matrix not numerically positive semidefinite")
        groups.append((columns, gram, rhs, eigenvalues.clamp_min(0.), vectors,
                       vectors.T @ rhs))
        traces += float(torch.trace(gram)) * columns.numel()
    # One common ridge coefficient for all columns; depends on TRAIN features only.
    alpha = (max(1e-12, .01 * traces / (features.shape[1] * theta.shape[1]))
             if alpha_override is None else alpha_override)
    if not math.isfinite(alpha) or alpha <= 0:
        raise ValueError("positive finite ridge coefficient")
    return dict(x=features, weights=weights, residual=residual, groups=groups,
                alpha=alpha, target_clipped=clipped, bias_only=bias_only,
                full_shape=tuple(theta.shape), prepare_seconds=time.perf_counter()-started)


def direct(problem, radius):
    """Solve the convex ridge surrogate in one common Frobenius ball."""
    started = time.perf_counter()
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("positive finite common budget")
    alpha, groups = problem["alpha"], problem["groups"]

    def norm2(multiplier):
        return sum(float((coeff / (eigen + alpha + multiplier)[:, None]).square().sum())
                   for _, _, _, eigen, _, coeff in groups)

    lo, hi, iterations = 0., 0., 0
    if norm2(0.) > radius * radius:
        hi = 1.
        while norm2(hi) > radius * radius:
            hi *= 2.
            if not math.isfinite(hi):
                raise ArithmeticError("bounded trust-region multiplier")
        for _ in range(72):
            middle = (lo + hi) / 2.
            if norm2(middle) > radius * radius:
                lo = middle
            else:
                hi = middle
            iterations += 1
    result = torch.zeros((problem["x"].shape[1], problem["full_shape"][1]),
                         dtype=torch.float64)
    residual2 = 0.
    for columns, gram, rhs, eigen, vectors, coeff in groups:
        delta = vectors @ (coeff / (eigen + alpha + hi)[:, None])
        result[:, columns] = delta
        residual2 += float((2. * (gram @ delta - rhs + (alpha + hi) * delta)).square().sum())
    norm = float(torch.linalg.vector_norm(result))
    if not bool(torch.isfinite(result).all()) or norm > radius * (1 + 1e-10):
        raise ArithmeticError("direct proposal violates its finite common budget")
    stationarity = math.sqrt(residual2)
    diagnostic_gap = max(0., hi * (radius * radius - norm * norm)) + 2. * radius * stationarity
    full = torch.zeros(problem["full_shape"], dtype=torch.float64)
    if problem["bias_only"]:
        full[-1:] = result
    else:
        full = result
    elapsed = time.perf_counter()-started
    return full, dict(solve_seconds=elapsed, prepare_seconds=problem["prepare_seconds"],
        seconds_including_prepare=elapsed+problem["prepare_seconds"], ridge_alpha=alpha,
        multiplier=hi, scalar_bisections=iterations, gram_groups=len(groups),
        delta_l2=norm, stationarity_l2=stationarity,
        surrogate_suboptimality_numeric_bound=diagnostic_gap,
        bound_has_outward_rounding=False, backward_passes=0, optimizer_steps=0)


def surrogate(problem, delta):
    active = delta[-1:] if problem["bias_only"] else delta
    error = problem["x"] @ active - problem["residual"]
    return (problem["weights"] * error.square()).sum() + problem["alpha"] * active.square().sum()


def objective(image_y, speech_loss):
    finite(image_y, speech_loss)
    y = torch.cat((image_y, -.25 - .5 * speech_loss))
    if y.shape != (128,):
        raise ValueError("fixed 64-image plus 64-speech law")
    mean = y.mean()
    variance = (y - mean).square().mean()
    return mean - .1 * (torch.sqrt(1. + variance) - 1.)


def adam(problem, x, theta, target, lengths, image_y, radius, kind):
    started = time.perf_counter()
    finite(x, theta, target, lengths, image_y)
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("positive finite common budget")
    delta = torch.zeros_like(theta, requires_grad=True)
    optimizer = torch.optim.Adam([delta], lr=.003)
    mask = torch.arange(target.shape[1])[None, :] < lengths[:, None]
    for _ in range(64):
        optimizer.zero_grad(set_to_none=True)
        if kind == "surrogate":
            loss = surrogate(problem, delta)
        elif kind == "ndu":
            prediction = torch.tanh(x @ (theta + delta))
            per_row = ((prediction-target).square() * mask).sum(1) / lengths
            loss = -objective(image_y, per_row)
        else:
            raise ValueError("fixed objective")
        finite(loss)
        loss.backward()
        finite(delta.grad)
        optimizer.step()
        with torch.no_grad():
            finite(delta)
            norm = torch.linalg.vector_norm(delta)
            if float(norm) > radius:
                delta.mul_(radius / norm)
    return delta.detach(), dict(seconds=time.perf_counter()-started,
        backward_passes=64, optimizer_steps=64, learning_rate=.003,
        full_encoder_backward_passes=0, objective=kind)


def score(x, theta, target, lengths, image_y):
    finite(x, theta, target, lengths, image_y)
    z = x @ theta
    prediction = torch.tanh(z)
    mask = torch.arange(target.shape[1])[None, :] < lengths[:, None]
    losses = ((prediction-target).square() * mask).sum(1) / lengths
    finite(z, prediction, losses)
    f = float(objective(image_y, losses))
    lo, hi = -4., 0.
    for _ in range(80):
        mid = (lo + hi) / 2.
        logcosh = abs(mid) + math.log1p(math.exp(-2. * abs(mid))) - math.log(2.)
        if 1.02 * mid + .005 * logcosh < f:
            lo = mid
        else:
            hi = mid
    curvature = 1. - 3. * prediction.square() + 2. * target * prediction
    return dict(speech_mse=float(losses.mean()), speech_p95_mse=float(torch.quantile(losses, .95)),
        speech_max_mse=float(losses.max()), per_example_speech_mse=losses.tolist(),
        image_mse=float((-.25-image_y).mean()), common_f=f, common_u=(lo+hi)/2.,
        valid_max_abs_preactivation=float(z[mask].abs().max()),
        target_curvature_min=float(curvature[mask].min()),
        uniform_convex_slab=bool((z[mask].abs() <= .5 * math.log(2.)).all()),
        full_budget_convexity_proved=False)
