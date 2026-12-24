"""Two free contract parameters and three shared directions of the killed readout."""

from functools import lru_cache
import numpy as np

try:
    import torch
except ModuleNotFoundError:
    torch = None
from scipy.special import ndtr
from killed import Killed
from strip import Strip, Contract

# SHARED
RANGES = ((0.001, 0.100), (0.823, 0.854))


@lru_cache(1)
def constants():
    c = Strip()
    p = c.p
    a, s, z, q = c.a, c.s, c.eta + c.a, c.zq

    def b(y):
        return (ndtr(y * s) - np.exp((z * z - y * y) * s * s / 2) * ndtr(-z * s)) / (z + y)

    pdf = lambda v: np.exp(-v * v / 2) / np.sqrt(2 * np.pi)
    fx = -2 * pdf(a * s) / s - 2 * a * ndtr(a * s)
    gx = -a + q * (1 - 2 * ndtr(q * s)) - 2 * pdf(q * s) / s
    jx = (2 * ndtr(q * s) - 1) / (c.s2 * q)
    return c, b(a) + b(-a), b(q) + b(-q), fx, gx, jx


def terms(lam, rho):
    c, sa, sq, f, g, j = constants()
    p = c.p
    rm = p.q * p.m
    e = np.exp(rm)
    k = (c.eta * p.delta / (c.eta - 1)) / (e - 1 + (1 - p.tax) * lam + c.eta * (sa - rho * sq))
    slope = f - rho * g
    book = -f / rm + (e / rm - rho) * g + rho * j / p.m
    w = slope / (slope - book)
    u = 1 - w - w / rm
    v = w * e / rm - rho
    return k, k * rho, v / (u + v), w


def physical(lam, rho):
    k, _, _, _ = terms(lam, rho)
    c = constants()[0]
    p = c.p
    d = 1 / (p.m * np.exp(p.m * p.q) + lam / p.q)
    return Contract(coupon=lam * d, alpha=k * (p.m * rho + lam / p.q))


def nominal():
    c = constants()[0]
    return c.p.coupon / c.D, c.Q / c.D


def differences(lam, rho):
    a = terms(lam, rho)
    b = terms(*nominal())
    return [a[0] - b[0], a[0] * (rho - nominal()[1]), a[2] - b[2]]


def coefficients(logits):
    values = []
    for z, v, (lo, hi) in zip(logits.double().unbind(-1), nominal(), RANGES, strict=True):
        values.append(lo + (hi - lo) * (z + np.log((v - lo) / (hi - v))).sigmoid())
    return torch.stack(differences(*values), -1).to(logits.dtype)


def fields(age, x):
    """Evaluate S, h0, d/dK, d/d(K rho), d/dbeta everywhere at once."""
    op = Killed()
    c, sa, sq, f, g, j = constants()
    r, q, m = c.p.r, c.p.q, c.p.m
    u = np.asarray(age)
    x = np.asarray(x)
    survival, equity, loss = np.moveaxis(op.moments(u, x), -1, 0)
    h = 8 * equity + 6 * (loss - survival)
    df = op.hit(u + m, x, 0.0) - op.hit(u, x, 0.0)
    hit, hitj = op.hit(u, x, q, moment=True)
    end, endj = op.hit(u + m, x, q, moment=True)
    dg = end - hit
    dj = endj - hitj - u * dg
    tail = op.infinity(x, r, op.mu) - op.hit(u, x, r)
    future = op.infinity(x, r, op.mu) - op.hit(u + m, x, r)

    def carry(k, d):
        return (np.exp(-k * u) * d + np.exp(k * m) * future - tail) / k

    fixed = (np.exp(-r * u) * survival - tail) / r
    hk = 8 * np.exp(r * u) * (c.eta * sa * fixed - carry(r, df))
    hr = 8 * np.exp(r * u) * (-c.eta * sq * fixed + carry(r - q, dg))
    hb = 6 * (np.exp(q * u) * (dg - (g - f) * dj / j) - df)
    return np.stack([survival, h, hk + nominal()[1] * hr, hr, hb], -1)


@lru_cache(1)
def contract_grid():
    arr = fields(np.linspace(0, 3, 769)[:, None], np.linspace(0.05, 0.35, 193)[None, :])
    rest = fields(0, 0.2)
    assert np.isfinite(arr).all() and rest[0] == 1
    data = torch.from_numpy(np.concatenate([arr.ravel(), rest[2:]]))
    return data, -float(rest[1])
