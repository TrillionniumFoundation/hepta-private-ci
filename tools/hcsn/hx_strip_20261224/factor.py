"""Closed-loop two-boundary product codes from a weighted low-rank trigram fit."""

import json
import math
import time

import numpy as np
import torch
from scipy.special import logsumexp

from language import text
from tracking import controller


def design(rows, k, h=21, reg=20.0, steps=16, mm_steps=0, optimizer=None):
    cur = rows[:, :-1]
    lag = np.pad(cur[:, :-1], ((0, 0), (1, 0)), constant_values=k)
    counts = np.bincount(
        ((lag * k + cur) * k + rows[:, 1:]).ravel(), minlength=(k + 1) * k * k
    ).reshape(k + 1, k, k)
    n = counts.sum(-1).astype(float)
    prior = counts.sum(0) + 1.0
    prior /= prior.sum(-1, keepdims=True)
    bias = np.log(counts.sum((0, 1)) + 1.0)
    bias -= bias.mean()
    teacher = np.log((counts + 32 * prior) / (n[:, :, None] + 32)) - bias
    teacher -= teacher.mean(-1, keepdims=True)
    # Shared SVD of the one-token conditional initializes the emission and current factors.
    logs = np.log(prior) - bias
    u, s, vt = np.linalg.svd(logs - logs.mean(1, keepdims=True), full_matrices=False)
    cur = u[:, :h] * np.sqrt(s[:h])
    out = vt[:h].T * np.sqrt(s[:h])
    prev = np.ones((k + 1, h))
    eye = reg * np.eye(h)

    def block(other, basis, w, val):
        mat = np.einsum("ij,ja,jb->iab", w, other, other, optimize=True)
        rhs = (w[..., None] * other * (val @ basis)).sum(1)
        normal = mat * (basis.T @ basis) + eye
        return np.linalg.solve(normal, rhs[..., None])[..., 0]

    path = []
    for _ in range(steps):
        prev = block(cur, out, n, teacher)
        cur = block(prev, out, n.T, teacher.transpose(1, 0, 2))
        code = (prev[:, None, :] * cur).reshape(-1, h)
        weight = n.reshape(-1, 1)
        out = np.linalg.solve(
            code.T @ (weight * code) + eye, code.T @ (weight * teacher.reshape(-1, k))
        ).T
        residual = teacher.reshape(-1, k) - code @ out.T
        path.append(
            float(((residual**2) * weight).sum() + reg * sum((v * v).sum() for v in [prev, cur, out]))
        )
    if (np.diff(path) > 1e-6).any():
        raise ArithmeticError("alternating ridge objective increased")
    if optimizer is not None:
        if mm_steps:
            raise ValueError("select only one optimizer")
        prev, cur, out, path = optimizer(prev, cur, out, bias, counts, n, prior)
    if mm_steps:
        # A categorical convex upper bound in the small count table. No derivative
        # crosses an encoder step. reg in this phase equals four times the penalty.
        reg = 2.0
        eye = reg * np.eye(h)
        target_mass = 0.98 * counts + 0.02 * n[..., None] * prior

        def objective(score):
            nll = (n * logsumexp(score, axis=-1)).sum() - (target_mass * score).sum()
            return float(nll + reg / 4 * sum((t * t).sum() for t in (cur, prev, out)))

        score = (code @ out.T).reshape(k + 1, k, k) + bias
        path = [objective(score)]
        for _ in range(mm_steps):
            probs = np.exp(score - logsumexp(score, axis=-1, keepdims=True))
            delta = target_mass - n[..., None] * probs
            pseudo = score - bias + 2 * delta / np.maximum(n[..., None], 1.0)
            prev = block(cur, out, n, pseudo)
            cur = block(prev, out, n.T, pseudo.transpose(1, 0, 2))
            code = (prev[:, None, :] * cur).reshape(-1, h)
            out = np.linalg.solve(
                code.T @ (weight * code) + eye, code.T @ (weight * pseudo.reshape(-1, k))
            ).T
            score = (code @ out.T).reshape(k + 1, k, k) + bias
            path.append(objective(score))
        if np.any(np.diff(path) > 1e-7):
            raise ArithmeticError("penalized log loss increased")
    lo, hi = abs(cur).max(0), abs(prev).max(0)
    lower = 0.048 * np.column_stack((cur / lo, prev[:k] / hi))
    bos = 0.048 * prev[-1] / hi
    return (
        lower,
        bos,
        (out * (lo * hi / 0.048)).T,
        bias,
        path,
        0.048 * np.average(prev, axis=0, weights=n.sum(1)) / hi,
    )


def bits(logits, labels):
    return float(
        np.mean(
            logsumexp(logits, axis=2) - np.take_along_axis(logits, labels[..., None], axis=2)[..., 0]
        )
        / math.log(2)
    )


def run(mm_steps=0, data=text, optimizer=None):
    torch.set_num_threads(1)
    (train, _, test), k = data()
    start = time.process_time()
    lower, bos, readout, bias, path, mean = design(
        train.numpy(), k, mm_steps=mm_steps, optimizer=optimizer
    )
    fit = time.process_time() - start
    step, needed, span = controller()
    setup = time.process_time() - start - fit
    inputs, labels = test[:, :-1].numpy(), test[:, 1:].numpy()
    h = len(bos)
    tic = time.process_time()
    actual, send = [], []
    first = second = (0.0, 0.0, 0.0)
    prev = bos
    for ids in inputs.T:
        first = step(lower[ids], first, 0)
        message = first[1]
        target = message[:, :h] * prev / 0.048
        second = step(target, second, 1)
        prev = message[:, h:]
        send.append(message)
        actual.append(second[1])
    upper = np.stack(actual, 1)
    logits = upper @ readout + bias
    score = bits(logits, labels)
    forward = time.process_time() - tic
    # Independent, parallel algebraic evaluation. It sees no recurrent physical states.
    tic = time.process_time()
    direct = lower[inputs]
    lag = np.broadcast_to(bos, direct[:, :, h:].shape).copy()
    lag[:, 1:] = direct[:, :-1, h:]
    ideal = direct[:, :, :h] * lag / 0.048
    linear = ideal @ readout + bias
    reference = bits(linear, labels)
    outside = time.process_time() - tic
    if abs(logits - linear).max() > 1e-7:
        raise ArithmeticError("feedback mismatch")
    return dict(
        parameters=sum(v.size for v in [lower, bos, readout, bias]),
        objective=path,
        test_bpc=score,
        algebraic_bpc=reference,
        mean_lag_bpc=bits((direct[:, :, :h] * mean / 0.048) @ readout + bias, labels),
        max_lower_error=abs(np.stack(send, 1) - direct).max(),
        max_upper_error=abs(upper - ideal).max(),
        max_logit=abs(linear - logits).max(),
        fit_cpu=fit,
        setup_cpu=setup,
        forward_and_score_cpu=forward,
        algebraic_and_score_cpu=outside,
        inverse_range=span,
        max_needed=needed,
    )


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--mm-steps", type=int, default=0)
    iterations = ap.parse_args().mm_steps
    if iterations < 0:
        ap.error("nonnegative iteration count required")
    print(json.dumps(run(iterations), indent=2, allow_nan=False))
