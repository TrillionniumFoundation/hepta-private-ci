"""Two indistinguishable boundary histories and a causal inverse from margin samples."""

import json
from math import e
import mpmath as mp
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from cell import contract


def prices(x, a, exp, coeff):
    k, b, A, u, w = coeff
    y = exp(-x)
    c = 1 + (-k * y / 4 + A * y**3 + (u + w * x) * y**4) / b
    p = (1 + 3 * x) * y**3
    f = (0.625 + 0.5 * x) * y**2
    m = (3 * c + 9 * p + 4 * a * f) / 16
    dx = (
        3 / b * (k / 4 - 3 * A * y**2 - (4 * u - w + 4 * w * x) * y**3)
        - 81 * x * y**2
        - 4 * a * (0.75 + x) * y
    ) / 16
    return m, f, dx


def collision():
    iv = mp.iv
    iv.dps = 50
    coeff = [iv.mpf(v.numerator) / v.denominator for v in contract()[3:]]

    def check(x, a):
        return prices(iv.mpf(x), iv.mpf(a), iv.exp, coeff)

    m, _, _ = check("1.5", ".5")
    lo, _, _ = check("1.8", "1")
    hi, _, _ = check("2.4", "1")
    end, _, _ = check("2.6", ".5")
    _, f1, dx1 = check("1.8", ".5")
    _, f2, dx2 = check("2.4", "1")
    gap = f1 / 2 - f2
    assert lo < m and hi < m and m < end and dx1 < 0 < dx2
    assert gap > iv.mpf(".00581")
    coeff = list(map(float, contract()[3:]))

    def fun(x, a):
        return prices(x, a, np.exp, coeff)

    initial = [1.5, brentq(lambda x: fun(x, 0.5)[0] - float(m.mid), 2.4, 2.6)]

    def field(t, z):
        x, a, count = z
        _, f, dx = fun(x, a)
        da = 0.5 - (0.5 + f) * a
        return [-da * f / (4 * dx * np.exp(-x)), da, a * f]

    rows = []
    for x0 in initial:
        sol = solve_ivp(
            field,
            (0, 100),
            (x0, 0.5, 0.0),
            method="DOP853",
            atol=1e-13,
            rtol=1e-13,
            t_eval=np.linspace(0, 100, 1001),
        )
        assert sol.success
        x, a, n = sol.y
        error = float(np.max(np.abs(fun(x, a)[0] - float(m.mid))))
        assert error < 1e-11
        rows.append(
            dict(initial=x0, end=float(x[-1]), integrated=float(n[-1]), drift=error)
        )
    return dict(
        common=float(m.mid),
        derivatives=[float(dx1.mid), float(dx2.mid)],
        gap=float(gap.mid),
        branches=rows,
    )


def bounds(eta, g=3.0, nu=0.65):
    k, b, *_ = map(float, contract()[3:])
    p, l = 3 * k / (64 * b), (27 / e + 3) / 16
    d = (l + 0.375) / (1 - eta * (p + 0.375))
    r = 0.75 * (d + (l + 0.375) * (1 + eta * d))
    q = (g + eta) * r + 2 * g * nu * d
    return dict(
        eta=eta,
        boundary=d,
        continuous=1 + (eta + 2 * g) * d,
        energy=1 + (eta + g) * d,
        mesh_limit=1 / q,
    )


def propagation():
    k, b, A, u, w = map(float, contract()[3:])

    def field(z, v, rate):
        r, a, h = z
        x = 0.36 - v - 3 * (r - h)
        y = np.maximum(x, 0.0)
        p = np.exp(-y)
        c = 1 + (-k * p / 4 + A * p**3 + (u + w * y) * p**4) / b
        risk = (1 + 3 * y) * p**3
        f = np.where(
            x >= 0,
            (0.625 + 0.5 * y) * p * p,
            1 - 0.375 * np.exp(np.minimum(2 * x, 0.0)),
        )
        return np.array(
            [
                0.75 * ((3 * c + 9 * risk + 4 * a * f) / 16 - r),
                0.5 - (0.5 + f) * a,
                rate * (r - h),
            ]
        )

    def rk(z, v, rate, dt):
        k1 = field(z, v, rate)
        k2 = field(z + 0.5 * dt * k1, v, rate)
        k3 = field(z + 0.5 * dt * k2, v, rate)
        k4 = field(z + dt * k3, v, rate)
        return z + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6

    rng = np.random.default_rng(50)
    rates = np.tile([0.06, 0.3, 0.52, 0.65], 8)
    trials = []
    for dt in (0.02, 0.2, 1.0):
        n = round(100 / dt)
        steps = max(1, round(dt / 0.1))
        z = rng.uniform(0, 1, (3, len(rates)))
        # One forward trajectory plus two noisy and two clean observers.
        state = np.broadcast_to(z[:, None, :], (3, 5, len(rates))).copy()
        eta = np.array([0.0, 0.0, 1.0, 1.0])[:, None]
        error = np.zeros(4)
        lo, hi = 100.0, -100.0
        for t in range(n):
            v = 0.33 * np.sin(0.7 * t * dt) + rng.normal(0, 0.2, len(rates))
            r, _, h = state
            margin = 0.36 - v - 3 * (r[0] - h[0])
            lo, hi = min(lo, float(margin.min())), max(hi, float(margin.max()))
            received = eta * r[0] - margin
            received[1::2] += rng.uniform(-1e-5, 1e-5, len(rates))
            guessed = 0.36 + received - (eta + 3) * r[1:] + 3 * h[1:]
            error = np.maximum(error, np.max(np.abs(guessed - v), axis=1))
            held = np.vstack((v, guessed))
            for _ in range(steps):
                state = rk(state, held, rates, dt / steps)
        assert error[::2].max() < 1e-10 and lo < 0 < hi
        trials.append(
            dict(
                duration=dt,
                samples=n,
                margins=[lo, hi],
                exact=error[::2].tolist(),
                noisy=error[1::2].tolist(),
            )
        )
    return trials


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                collision=collision(),
                bounds=[bounds(0), bounds(1)],
                sampled=propagation(),
            ),
            indent=2,
            allow_nan=False,
        )
    )
