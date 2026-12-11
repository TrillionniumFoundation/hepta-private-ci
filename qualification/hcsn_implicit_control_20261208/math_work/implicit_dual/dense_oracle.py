"""Independent dense primal oracle: no import of the pinned pricing module.

Builds its own Bernoulli rates, augmented step, and discounted Bellman solve.
It deliberately uses ordinary dense matrices for validation, not performance.
"""
from pathlib import Path
import numpy as np
from scipy.optimize import brentq


GEOMETRY = Path(__file__).resolve().parent / "upstream/varpro_pilot/source/geometry.npz"


def bernoulli(x):
    x = np.asarray(x, dtype=float)
    out = np.empty_like(x)
    small = np.abs(x) < 1e-6
    out[small] = 1 - x[small] / 2 + x[small] ** 2 / 12 - x[small] ** 4 / 720
    out[~small] = x[~small] / np.expm1(x[~small])
    return out


def transition(control, dt):
    with np.load(GEOMETRY, allow_pickle=False) as data:
        force, reset, reward = data["force"].copy(), data["reset"].copy(), data["reward"][:, 0].copy()
        dx = float(data["dx"])
    n, age = len(force), round(.05 / dt)
    pe = (.48 - (.004 / 1.3) * control - force) * dx / .004
    up = .004 / dx ** 2 * bernoulli(-pe)
    down = .004 / dx ** 2 * bernoulli(pe)
    up[-1] = 0
    Q = np.diag(-up-down) + np.diag(up[:-1], 1) + np.diag(down[1:], -1)
    S = np.linalg.solve(np.eye(n) - dt * Q, np.eye(n))
    k = np.zeros(n)
    k[0] = down[0]
    event = dt * S @ k
    P = np.zeros((n + age, n + age))
    P[:n, :n] = S
    P[:n, -1] = event
    P[n, :n] = reset
    for j in range(1, age):
        P[n+j, n+j-1] = 1
    return P, event, reward


def fields(control, discount, dt):
    P, event, reward = transition(control, dt)
    n = len(reward)
    z = np.exp(-discount * dt)
    omz = -np.expm1(-discount * dt)
    source = np.zeros((len(P), 2))
    source[:n, 0] = dt * reward
    source[:n, 1] = z * event
    raw = np.linalg.solve(np.eye(len(P)) - z * P, source)
    return raw * np.array([omz / (dt * reward.max()), omz / z])


def solve(drive, law, gains, discount, dt, limit=30.):
    def residual(u):
        return u - limit * np.tanh((drive + gains @ (law @ fields(u, discount, dt))) / limit)
    u = float(brentq(residual, -limit, limit, xtol=2e-13, rtol=4*np.finfo(float).eps))
    values = fields(u, discount, dt)
    return np.r_[u, law @ values]
