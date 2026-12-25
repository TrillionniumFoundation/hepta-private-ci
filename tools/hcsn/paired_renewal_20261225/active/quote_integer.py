"""Independent fixed point oracle for HIA repricing, including physical boundary packets."""

import math
import numpy as np
import torch

from quote_src import (
    R,
    HARMONIC,
    CURVE,
    SHIFT,
    BOUND,
    BASE,
    FACTOR,
    FEEDBACK,
    MODEL,
    OUTPUT,
)
from native_src import Q, HEAD, TOTAL
from native_check import quant, rshift, lookup
from quotes import B0, BPRIME, Q0, DQ, boundary
from paired import RHO


def pack(net, tables):
    params = np.concatenate(
        [p.detach().cpu().numpy().flatten() for p in net.parameters()]
    )
    if params.size != 1782 or np.abs(params).max() > 24:
        raise ValueError("weights")
    h = RHO / (2 * math.pi) * np.sin(2 * math.pi * np.arange(16385) / 16384)
    mark = torch.linspace(-1, 1, 8193, dtype=torch.float64)
    b = boundary(Q0 + DQ * mark).numpy()
    curve = tables[1].numpy().flatten()
    if len(curve) != 19200 or np.abs(curve).max() > 3:
        raise ValueError("curve")
    model = np.concatenate(
        [
            quant(params),
            quant(h),
            np.rint(curve * R).astype("<i8"),
            np.rint(R * np.log(b / B0)).astype("<i8"),
            np.rint((1 << 40) * b).astype("<i8"),
            [round((1 << 40) * B0), round(Q / (DQ * BPRIME)), int(net.feedback)],
        ]
    )
    if model.dtype != np.int64 or len(model) != MODEL:
        raise ValueError("packed")
    if not (np.diff(model[BOUND:BASE]) > 0).all():
        raise ArithmeticError("boundary order")
    if (
        max(abs(int(x) - int(model[BASE])) for x in model[BOUND:BASE])
        * int(model[FACTOR])
        + (1 << 39)
        >= 1 << 63
    ):
        raise ArithmeticError("receiver overflow")
    return model


def numrate(u, m, M):
    q = np.clip(m + Q, 0, 2 * Q - 1)
    shift = lookup(M[SHIFT:BOUND], q, 10)
    x = (
        round(0.121 * R)
        - rshift(np.clip(u, -4 * Q, 4 * Q) * round(0.086 * R), 22)
        - shift
    )
    i, p = np.divmod(q * 96, R)
    j, t = np.divmod(np.clip(x * 200, 0, 100 * R - 1), R)
    coeff = M[CURVE:SHIFT].reshape(12, 100, 4, 4)[i, j]

    def horn(c, t):
        a = c[..., 3]
        for k in [2, 1, 0]:
            a = c[..., k] + rshift(a * t, 26)
        return a

    a = horn(horn(coeff, t[..., None]), p).clip(0, R)
    return rshift(a * a, 30)


def fixed(X, M):
    n = len(X)
    result = np.zeros((n, OUTPUT), dtype=np.int64)
    layers = result[:, :HEAD].reshape(n, 2, 9, 72)
    quotes = result[:, TOTAL:].reshape(n, 2, 8, 48)
    for j, (a, b) in enumerate([(0, 288), (312, 1464)]):
        w = M[a:b].reshape(24, -1)
        u = rshift(X @ w.T + Q * M[b : b + 24], 22)
        state = layers[:, j]
        for t in range(8):
            last = state[:, t]
            mean = rshift(last[:, :24] + last[:, 24:48], 1) * M[FEEDBACK]
            v = numrate(u[:, t], mean, M)
            old = last[:, 48:]
            phi = (v + old) % Q
            ac = lookup(M[HARMONIC:CURVE], phi, 8) - lookup(M[HARMONIC:CURVE], old, 8)
            new = state[:, t + 1]
            new[:, 48:] = phi
            new[:, :48] = (
                rshift(last[:, :48], 1) + np.concatenate([v + ac, v - ac], 1) - Q // 2
            )
        y = state[:, 1:, :48]
        if np.abs(y).max() >= Q:
            raise ArithmeticError("pressure guard")
        quotes[:, j] = lookup(M[BOUND:BASE], y + Q, 10)
        X = rshift((quotes[:, j] - M[BASE]) * M[FACTOR], 40)
    result[:, HEAD:TOTAL] = rshift(
        X.sum(1) @ M[1488:1776].reshape(6, 48).T + 8 * Q * M[1776:1782], 25
    )
    return result
