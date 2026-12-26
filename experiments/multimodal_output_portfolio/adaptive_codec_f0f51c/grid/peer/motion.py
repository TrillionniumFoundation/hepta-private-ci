"""Independent FP64 Hepta transport for the three-readout receiver.

Advance a shrinking prefix and four moments. Do not use the result as a full law.
The first possible re-entry updates mass only after our last boundary readout.
"""

import math

import numpy as np
from scipy.special import expit

MU, SIGMA, R = -0.5, 0.25, 0.5
H, DT, RESET = 0.05, 0.0125, 0.2
LOW, SPAN = -0.45, 0.4
RATE = 0.5 * SIGMA**2 / H**2
K = (math.sqrt(MU**2 + 2 * R * SIGMA**2) + MU) / SIGMA**2
SCALE = (2 * K + math.expm1(-2 * K)) / (R * K)
DECAY = math.exp(-0.1 * R)
X = (np.arange(40) + 0.5) * H
PROJ = np.stack((np.ones(40), X, np.exp(-K * X), np.exp(-2 * K * X)), 1)


def start(b):
    pos = (RESET - b) / H - 0.5
    i = np.floor(pos).astype(np.int64)
    r = pos - i
    # Evaluate the centered cubic B-spline directly on the four neighboring cells.
    u = np.abs(r[..., None] - np.arange(-1, 3))
    a = np.where(u < 1, 4 - 6 * u * u + 3 * u**3, (2 - u) ** 3).clip(0)
    a /= a.sum(-1, keepdims=True)
    grid = np.zeros((*b.shape, 40))
    np.put_along_axis(grid, i[..., None] + np.arange(-1, 3), a, axis=2)
    return (grid @ PROJ).transpose(2, 0, 1), grid[:, :, :11], np.zeros_like(b)


def constrained(raw):
    gains = (0.020 + 0.104 * expit(raw[28:44].reshape(8, 2))) * np.array([-1.0, 1.0])
    g = np.tanh(raw[44:52])
    w = np.tanh(raw[52:].reshape(4, 4))
    level = np.maximum(1.0, np.abs(w).sum(1) + np.abs(g[4:]))
    g[4:] /= level
    return gains, g, w / level[:, None]


def advance(b, params):
    p = params["core.raw"]
    gains, g, w = constrained(p)
    (m, y, a1, a2), f, waiting = start(b)
    for step in range(12):
        h = K * (RESET - b)
        psi = np.exp(-h) * (2 - np.exp(-h))
        risk = (1 - DECAY) / (1 - DECAY * psi) * (2 * a1 - a2 + waiting * psi)
        I = (b + SIGMA**2 * K / (2 * R)) / R
        value = I + (h + np.expm1(-h)) / (R * K)
        call = ((K * y + a1 - m) / (R * K) + waiting * value - (1 - m) * I) / SCALE
        z = 2 * (b - LOW) / SPAN - 1
        drive = p[20:28] + g * z + gains[:, 0] * call + gains[:, 1] * risk
        drive[:, :4] += p[:20].reshape(4, 5) @ clock(step)
        drive[:, 4:] += z[:, :4] @ w.T
        velocity = 1.5 * (LOW + SPAN * expit(drive) - b)
        b = b + DT * velocity
        if step % 4 == 3:
            yield b
        if step == 11:
            return
        r = RATE + (MU - velocity) / (2 * H)
        l = 2 * RATE - r
        zero = f[:, :, 0]
        waiting = waiting * math.exp(R * DT) + zero * (
            2 * RATE * DT * math.exp(-7.5 * R * DT)
        )
        y += DT * H * ((r - l) * m + (l - RATE) * zero)
        for rate, moment in ((K, a1), (2 * K, a2)):
            jump = r * np.expm1(-rate * H) + l * np.expm1(rate * H)
            left = (l - 2 * RATE) * np.exp(-rate * H / 2) - l * np.exp(rate * H / 2)
            moment += DT * (jump * moment + left * zero)
        m -= 2 * RATE * DT * zero
        if f.shape[2] >= 2:
            following = (1 - 2 * RATE * DT) * f[:, :, :-1] + DT * l[:, :, None] * f[
                :, :, 1:
            ]
            following[:, :, 0] -= DT * r * zero
            following[:, :, 1:] += DT * r[:, :, None] * f[:, :, :-2]
            f = following


def clock(step):
    u = (step // 4 + 1) / 6
    return np.array([u, u * u, math.sin(math.pi * u), math.cos(math.pi * u), 1.0])


def triplet(b, params, kind):
    if b.ndim != 2 or b.shape[1] != 8 or not ((LOW <= b) & (b <= LOW + SPAN)).all():
        raise ValueError("initial state")
    if kind == "H":
        return np.stack(list(advance(b, params)), 1)
    if kind == "F":
        return np.repeat(b[:, None], 3, axis=1)
    if kind != "R":
        raise ValueError("evolution")
    out = []
    for step in range(12):
        u = np.c_[2 * (b - LOW) / SPAN - 1, np.broadcast_to(clock(step), (len(b), 5))]
        target = LOW + SPAN * expit(
            u @ params["core.map.weight"].T + params["core.map.bias"]
        )
        b = b + 1.5 * DT * (target - b)
        if step % 4 == 3:
            out.append(b)
    return np.stack(out, 1)
