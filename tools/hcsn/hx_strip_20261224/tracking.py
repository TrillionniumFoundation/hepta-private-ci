"""A causal two-tap logit approximation with closed-loop boundary tracking."""

import json
import math
import time

import numpy as np
import torch
from scipy.interpolate import BPoly, CubicSpline
from scipy.special import logsumexp

from language import text
from model import ADAPT, BETA, CALL, FEEDBACK, PANIC, REST, RHO, SPAN, ZETA
from strip import Strip


def design(rows, k, h=24):
    # Conditional counts. Index k is the beginning-of-block marker.
    cur = rows[:, :-1]
    lag = np.pad(cur[:, :-1], ((0, 0), (1, 0)), constant_values=k)
    counts = np.bincount(
        ((lag * k + cur) * k + rows[:, 1:]).ravel(), minlength=(k + 1) * k * k
    ).reshape(k + 1, k, k)
    n = counts.sum(-1).reshape(-1, 1)
    prior = counts.sum(0) + 1.0
    prior /= prior.sum(-1, keepdims=True)
    teach = np.log((counts.reshape(-1, k) + 32 * np.tile(prior, (k + 1, 1))) / (n + 32))
    teach -= teach.mean(1, keepdims=True)
    i, j = np.indices((k + 1, k)).reshape(2, -1)
    keys = np.vstack([np.eye(k), np.zeros(k)])

    def regress(code):
        v = np.column_stack((code[j], code[i], np.ones(len(i))))
        reg = np.eye(v.shape[1]) * 10.0
        reg[-1, -1] = 0.0
        return np.linalg.solve(v.T @ (n * v) + reg, v.T @ (n * teach))

    first = regress(keys)
    trials = np.column_stack((first[:k], first[k : 2 * k]))
    scale = np.sqrt(counts.sum((0, 2)) + 10)[:, None]
    u = np.linalg.svd(scale * trials, full_matrices=False)[0][:, :h]
    code = u / scale
    code /= np.abs(code).max(0)
    code *= np.sign(code[np.abs(code).argmax(0), np.arange(h)])
    compact = np.vstack([code, np.zeros(h)])
    # Set common RMS before ridge regression, then use only boundary coordinates.
    compact /= np.sqrt((compact[j] ** 2 * n).sum(0) / n.sum())
    w = regress(compact)
    index = np.column_stack([compact[j], compact[i]])
    basis = np.linalg.svd(np.sqrt(n) * (index @ w[:-1]), full_matrices=False)[2][:h]
    mix = w[:-1] @ basis.T
    low = 0.048 / abs(compact).max(0)
    high = 0.048 / abs(index @ mix).max(0)
    mix = mix * high / np.tile(low, 2)[:, None]
    return compact[:k] * low, mix[:h], mix[h:], basis / high[:, None], w[-1]


def controller():
    # Approximate the inverse on the increasing/decreasing branch validated in validate.py.
    field = BPoly(Strip().table().transpose(1, 0, 2), np.arange(257) / 256)
    center = field(REST)
    knots = np.linspace(0.06, 0.46, 4097)
    ordinate = (field(knots) - center) @ np.array([CALL, PANIC])
    recover = CubicSpline(ordinate[::-1], knots[::-1], extrapolate=False)
    max_needed = [0.0, 0.0]

    def step(target, state, layer):
        y, b, a = state
        needed = (target - (1 - ZETA) * b) / ZETA
        max_needed[layer] = max(max_needed[layer], np.abs(needed).max())
        margin = recover(needed)
        if not np.isfinite(margin).all():
            raise ValueError("saturated control, no silent clipping")
        v = np.arctanh((margin - REST) / SPAN)
        drive = (v - RHO * y) / (1 - RHO) + FEEDBACK * b - a
        # Execute the original substeps. Only the resulting boundary goes upstream.
        y = RHO * y + (1 - RHO) * (drive - FEEDBACK * b + a)
        c, p = np.moveaxis(field(REST + SPAN * np.tanh(y)) - center, -1, 0)
        b = (1 - ZETA) * b + ZETA * (CALL * c + PANIC * p)
        a = (1 - BETA) * a + BETA * ADAPT * p
        return y, b, a

    return step, max_needed, [ordinate[-1], ordinate[0]]


def run():
    torch.set_num_threads(1)
    (train, _, test), k = text()
    start = time.process_time()
    embedding, now, lag, readout, bias = design(train.numpy(), k)
    solve_time = time.process_time() - start
    step, max_needed, span = controller()
    setup = time.process_time() - start - solve_time
    inputs, labels = test[:, :-1].numpy(), test[:, 1:].numpy()
    ideal = embedding[inputs]
    target = ideal @ now + np.pad(ideal[:, :-1], ((0, 0), (1, 0), (0, 0))) @ lag
    tic = time.process_time()
    rows, upper, prev = [], [], 0.0
    first = second = (0.0, 0.0, 0.0)
    for ids in inputs.T:
        first = step(embedding[ids], first, 0)
        upper_target = first[1] @ now
        if rows:
            upper_target += prev @ lag
        second = step(upper_target, second, 1)
        rows.append(first[1])
        upper.append(second[1])
        prev = first[1]
    actual = np.stack(upper, 1)
    logits = actual @ readout + bias
    forward = time.process_time() - tic
    nll = logsumexp(logits, axis=-1) - np.take_along_axis(logits, labels[..., None], axis=2)[..., 0]
    ideal_logits = target @ readout + bias
    if abs(logits - ideal_logits).max() > 1e-7:
        raise ArithmeticError("state tracking")
    return dict(
        parameters=sum(t.size for t in [embedding, now, lag, readout, bias]),
        test_bpc=nll.mean() / math.log(2),
        design_cpu=solve_time,
        setup_cpu=setup,
        forward_cpu=forward,
        max_needed=max_needed,
        inverse_range=span,
        max_lower_error=abs(np.stack(rows, 1) - ideal).max(),
        max_upper_error=abs(actual - target).max(),
        max_logit_error=abs(logits - ideal_logits).max(),
        max_upper_gain=float(abs(np.vstack([now, lag])).sum(0).max()),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
