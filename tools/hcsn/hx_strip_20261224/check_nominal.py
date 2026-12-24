"""Independent pricing and killing integrals for a nominal vintage continuum."""

import json
import argparse
from functools import lru_cache
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr, roots_legendre
from nominal import Nominal
from killed import Killed

GROWTH = (-0.029, -0.02, -0.005, -0.0049999, -1e-8, 0.0, 1e-8, 0.0049999, 0.005, 0.02)


@lru_cache(None)
def rule(n):
    x, w = roots_legendre(n)
    return (x + 1) / 2, w / 2


def transform(op, x, u, z):
    # Separate expression using the drift of the exponentially tilted passage density.
    s = op.physical.sigma
    k = np.sqrt(op.mu**2 + 2 * z * s * s)
    d = s * np.sqrt(u)
    return np.exp(-x * (k + op.mu) / s**2) * (
        ndtr((k * u - x) / d) + np.exp(2 * x * k / s**2) * ndtr((-k * u - x) / d)
    )


def inventory(op, x):
    p = op.physical
    t, w = rule(256)
    # Remaining maturities near zero require extra resolution.
    u = p.m * t**4
    a = np.exp(-op.growth * (p.m - u))
    x = np.asarray(x)[..., None]
    new = op.A * np.exp(-p.q * u) * transform(op, x, u, 0.0) - op.Q * transform(op, x, u, p.q)
    return (new * a * 4 * t**3) @ w / op.face


def direct(op, x):
    p = op.physical
    a, w = rule(96)
    s = x[:, None] * a
    d = x[:, None] - s
    root = op.eta + op.gamma
    cash = (
        p.delta * op.B * np.exp(s)
        - op.cost
        - op.D * transform(op, s, p.m, 0.0)
        + op.Q * transform(op, s, p.m, p.q)
    )
    v = -x * 2 * ((np.exp(op.eta * d) - np.exp(-op.gamma * d)) * cash @ w) / (root * op.var * op.B)
    new = op.D * transform(op, x, p.m, 0.0) - op.Q * transform(op, x, p.m, p.q)
    loss = ((1 - op.weight) * new + op.weight * inventory(op, x)) / op.loss0
    return np.stack([np.ones_like(x), v, loss], axis=-1)


def spatial(op, u, x):
    if u == 0:
        return direct(op, np.array([x]))[0]
    width = np.sqrt(op.var * u)
    a, w = rule(144)
    mid = x + op.mu * u
    lo = max(-mid / width, -12)
    z = lo + (12 - lo) * a
    y = mid + width * z
    density = np.exp(-z * z / 2) / np.sqrt(2 * np.pi) * (-np.expm1(-2 * x * y / (width * width)))
    return ((12 - lo) * w * density) @ direct(op, y)


def derivative(op):
    p = op.physical

    def slope(t, z):
        root = np.sqrt(op.mu**2 + 2 * z * op.var)
        v = root * np.sqrt(t / op.var)
        return (-op.mu + root * (1 - 2 * ndtr(v))) / op.var - 2 * np.exp(-v * v / 2) / np.sqrt(
            2 * np.pi * t * op.var
        )

    def integrand(y):
        t = p.m * y * y
        a = np.exp(op.growth * (t - p.m)) / op.face
        return 2 * y * a * (op.A * np.exp(-p.q * t) * slope(t, 0) - op.Q * slope(t, p.q))

    return quad(integrand, 0, 1, epsabs=2e-12)[0]


def solve(op):
    p = op.physical
    weighted = quad(lambda age: np.exp(-op.growth * age) / p.m, 0, p.m)[0]
    h = op.eta

    # Integrate the bounded debt piece separately from the two exponential tails.
    def debt(x):
        return np.exp(-h * x) * (
            -op.D * transform(op, x, p.m, 0) + op.Q * transform(op, x, p.m, p.q)
        )

    z = quad(debt, 0, 20, epsabs=1e-13, epsrel=1e-11)[0]
    error = z + p.delta * op.B / (h - 1) - op.cost / h
    t = np.linspace(0.04, 1, 41)
    v = lambda x: op.moments(0, x)[:, 1] * op.B
    step = 0.001
    l, m, a, b, r = [v(t + step * j) for j in (-2, -1, 0, 1, 2)]
    first = (l - 8 * m + 8 * b - r) / (12 * step)
    second = (-l + 16 * m - 30 * a + 16 * b - r) / (12 * step**2)
    ode = op.p.r * a - op.var * 0.5 * second - op.mu * first - op.cash(t)
    x = np.linspace(1e-5, 1.6, 2400)
    f = op.moments(0, x)
    assert (np.diff(f[:, 1]) > 0).all() and (np.diff(f[:, 2]) < 0).all()
    ages = (0.0, 0.012, 0.18, 1.25, 3.0)
    points = (0.065, 0.2, 0.335)
    errors = [abs(op.moments(u, x) - spatial(op, u, x)) for x in points for u in ages]
    return dict(
        growth=op.growth,
        face=op.face,
        B=op.B,
        w=op.weight,
        cap=op.cap,
        slopes=[op.new_slope, op.book_slope],
        loss0=op.loss0,
        face_error=abs(weighted - op.face),
        mode_error=abs(error),
        slope_error=abs(derivative(op) - op.book_slope),
        ode_error=float(np.abs(ode).max()),
        spatial=np.max(errors, axis=0).tolist(),
        cases=len(errors),
    )


def run():
    rows = [solve(Nominal(b)) for b in GROWTH]
    for k in ("face_error", "slope_error", "mode_error", "ode_error", "spatial"):
        z = np.max([a[k] for a in rows], axis=0)
        print(k, z)
    x = np.linspace(0.055, 0.345, 16)
    u = np.linspace(0, 3, 15)[:, None]
    a = Nominal(0.0)
    base = Killed()
    v = a.moments(u, x)
    err = float(np.max(abs(v - base.moments(u, x))))
    assert max(abs(a.B - base.c.B), abs(a.weight - base.c.weight), err) < 1e-12
    nearby = [float(np.max(abs(v - Nominal(b).moments(u, x)))) for b in (-1e-8, 1e-8)]
    print("limit", err, nearby)
    invalid = []
    for b in (-0.031, 0.03, 0.04, 0.1):
        try:
            Nominal(b)
        except ValueError as e:
            invalid.append([b, str(e)])
        else:
            raise AssertionError("outside the stated profile")
    return dict(rows=rows, limit=err, nearby=nearby, rejections=invalid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    out = run()
    for r in out["rows"]:
        assert max(r["face_error"], r["mode_error"], r["slope_error"], *r["spatial"]) < 2e-10
        assert r["ode_error"] < 4e-8
        assert 0 < r["w"] < r["cap"] < 1
    assert max(out["nearby"]) < 1e-7
    if not args.save:
        with open("nominal.json") as f:
            prior = json.load(f)
        assert len(prior["rows"]) == len(out["rows"])
        for a, b in zip(prior["rows"], out["rows"]):
            assert a.keys() == b.keys()
            for k in a:
                assert np.allclose(a[k], b[k], atol=4e-8 if k == "ode_error" else 1e-10, rtol=1e-10)
        assert prior["rejections"] == out["rejections"] and prior["limit"] < 1e-12
    if args.save:
        with open("nominal.json", "w") as f:
            print(json.dumps(out, indent=2, allow_nan=False), file=f)
