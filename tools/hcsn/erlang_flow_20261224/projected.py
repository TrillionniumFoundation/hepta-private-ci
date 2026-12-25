"""Fit a shared layer by projected response correction. Uses no Jacobian or adjoint."""

import csv
import json
import math
import sys
import numpy as np
from cell import GAIN, BIAS
from data import audio_bank, split
from invert import evaluate

ETA = 0.1
L0 = 0.75 * (27 / math.e + 3) / 16
D = L0 + 3 / 16 * 1.5
QB = D / (0.75 - GAIN * D)
Q = (GAIN + ETA) * QB
MODES = ("linear", "once", "correct", "converge")


def response(u):
    b = a = 0.5
    mem = []
    for drive in u:
        old = b
        b, a, _ = evaluate(BIAS - drive - GAIN * old, old, a)
        mem.append(GAIN * old + ETA * b)
    return np.stack(mem)


def design(x):
    flat = x.reshape(-1, x.shape[-1])
    return np.column_stack((flat, np.ones(len(flat))))


def matrix(x):
    u, s, vh = np.linalg.svd(design(x), full_matrices=False)
    good = s > s[0] * 1.0e-11
    return u[:, good], vh[good].T / s[good]


def solve(basis, target, mode):
    q, inv = basis
    shape = target.shape
    y = q.T @ target.reshape(-1, shape[-1])
    weights = y.copy()
    rest = response(np.zeros((len(target), 1, 1)))
    residuals = []
    steps = {"linear": 0, "once": 0, "correct": 1, "converge": 160}[mode]
    for step in range(steps + 1):
        drive = (q @ weights).reshape(shape)
        pred = drive if mode == "linear" else drive + (response(drive) - rest)
        r = q.T @ pred.reshape(-1, shape[-1]) - y
        norm = np.linalg.norm(r) / max(np.linalg.norm(y), 1.0e-12)
        if residuals and norm > Q * residuals[-1] + 1.0e-11:
            raise ArithmeticError("contraction failed")
        residuals.append(float(norm))
        if norm < 1.0e-9 or step == steps:
            break
        weights -= r
    if mode == "converge" and norm >= 1.0e-9:
        raise ArithmeticError("projection did not converge")
    return inv @ weights, pred, residuals


def predict(x, w, linear):
    shape = (*x.shape[:2], w.shape[1])
    u = (design(x) @ w).reshape(shape)
    if linear:
        return u
    return u + (response(u) - response(np.zeros((len(x), 1, 1))))


def recover():
    rng = np.random.default_rng(784)
    x = rng.normal(size=(64, 96, 13))
    w = rng.normal(size=(14, 6)) * 0.4
    y = predict(x, w, False)
    basis = matrix(x)
    recovered, _, history = solve(basis, y, "converge")
    err = np.linalg.norm(recovered - w)
    assert err < 1.0e-7
    out = dict(
        worst_factor=Q,
        fit_ratio_upper=1 / math.sqrt(1 - Q * Q),
        weight_error=float(err),
        trace=history,
    )
    x[:, :, 2] = x[:, :, 1]
    basis = matrix(x)
    w1, p, h = solve(basis, y, "converge")
    r = p - y
    norm = np.linalg.norm(basis[0].T @ r.reshape(-1, 6))
    assert norm < 1.0e-6 and np.linalg.norm(r) > 1.0
    out.update(
        rank=basis[0].shape[1],
        unreachable=float(np.linalg.norm(r)),
        projected=float(norm),
    )
    return out


def fit_task(task, fold, bank):
    train, _, test = split(task, fold, bank)
    y = np.eye(10)[train[1].numpy()]
    cos = np.cos(np.pi / 8 * (np.arange(8) + 0.5)[:, None] * np.arange(3))
    labels = (cos[:, None, :, None] * (y - y.mean(0))[None, :, None, :]).reshape(
        8, -1, 30
    )
    for mode in MODES:
        x, xt = [v[0].numpy().astype(float).transpose(1, 0, 2) for v in (train, test)]
        row = dict(task=task, fold=fold, mode=mode)
        for layer in [1, 2]:
            q, d = matrix(x)
            projected = q @ (q.T @ labels.reshape(-1, 30))
            sd = np.maximum(projected.std(0), 1.0e-5)
            target = labels * (0.4 / sd)
            w, z, stats = solve((q, d), target, mode)
            # Verify inference from the stored matrix, independently of the fit coordinates.
            x = predict(x, w, mode == "linear")
            roundtrip = float(abs(x - z).max())
            if roundtrip > 1.0e-5:
                raise ArithmeticError("unstable representation")
            xt = predict(xt, w, mode == "linear")
            row["rank" + str(layer)] = q.shape[1]
            row["updates" + str(layer)] = len(stats) - 1
            row["residual" + str(layer)] = stats[-1]
            row["roundtrip" + str(layer)] = roundtrip
        x = x.transpose(1, 0, 2).reshape(len(y), -1)
        xt = xt.transpose(1, 0, 2).reshape(len(xt[0]), -1)
        std = np.maximum(x.std(0), 0.05)
        z = (x - x.mean(0)) / std
        w = np.linalg.solve(
            z.T @ z / len(y) + 0.1 * np.eye(z.shape[1]), z.T @ (y - y.mean(0)) / len(y)
        )
        pred = (xt - x.mean(0)) / std @ w + y.mean(0)
        row["accuracy"] = float((pred.argmax(1) == test[1].numpy()).mean())
        yield row


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(recover(), indent=2, allow_nan=False))
    else:
        bank = audio_bank(sys.argv[1])
        writer = None
        for task in ("pen", "digits", "audio"):
            for fold in range(6):
                for row in fit_task(task, fold, bank):
                    if writer is None:
                        writer = csv.DictWriter(
                            sys.stdout, list(row), lineterminator="\n"
                        )
                        writer.writeheader()
                    writer.writerow(row)
                    sys.stdout.flush()
