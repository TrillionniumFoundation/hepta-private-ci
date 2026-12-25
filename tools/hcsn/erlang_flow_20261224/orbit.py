"""Shoot a real-time population cycle and differentiate its free period and phase."""

import json
import math
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import root
from analyze import stats
from cell import K, B, A, U, W

X = 0.36
BEQ, _, AEQ, *_ = stats(X)


def values(v, rate):
    b, a, h = v[:3]
    x = X - 3 * (b - h)
    y = max(x, 0.0)
    z = math.exp(-y)
    c = max(0.0, 1 + (-K * z / 4 + A * z**3 + (U + W * y) * z**4) / B)
    dc = (K * z / 4 - 3 * A * z**3 + (W - 4 * (U + W * y)) * z**4) / B if x > 0 else 0.0
    p, dp = (1 + 3 * y) * z**3, -9 * y * z**3
    f = (0.625 + 0.5 * x) * z**2 if x >= 0 else 1 - 0.375 * math.exp(2 * x)
    df = -(0.75 + y) * math.exp(-2 * abs(x))
    m = (3 * c + 9 * p + 4 * a * f) / 16
    q = -0.75 * 3 * (3 * dc + 9 * dp + 4 * a * df) / 16
    r = -3 * a * df
    field = np.array([0.75 * (m - b), 0.5 * (1 - a) - a * f, rate * (b - h)])
    jac = np.array([[q - 0.75, 0.75 * f / 4, -q], [-r, -0.5 - f, r], [rate, 0, -rate]])
    return field, jac, x, a * f


def initial(rate):
    def section(t, y):
        return y[0] - BEQ

    section.direction = 1
    y0 = np.array([BEQ + 0.075, AEQ, BEQ])
    res = solve_ivp(
        lambda t, y: values(y, rate)[0],
        (0, 800),
        y0,
        method="DOP853",
        events=section,
        rtol=1.0e-9,
        atol=1.0e-11,
        max_step=0.8,
    )
    if not res.success or len(res.t_events[0]) < 4:
        raise ValueError("failed to reach a periodic section")
    times = res.t_events[0]
    return np.r_[res.y_events[0][-1], times[-1] - times[-2]]


def return_map(z, rate, trace=False):
    def dynamics(t, state):
        f, j, *_ = values(state, rate)
        d = state[3:].reshape(3, 4)
        rhs = j @ d
        rhs[2, 3] += state[0] - state[2]
        out = np.empty_like(state)
        out[:3] = f
        out[3:] = rhs.ravel()
        return out

    init = np.r_[z[:3], np.column_stack((np.eye(3), np.zeros(3))).ravel()]
    r = solve_ivp(
        dynamics,
        (0, z[-1]),
        init,
        method="DOP853",
        rtol=4.0e-12,
        atol=1.0e-13,
        max_step=0.12,
        dense_output=trace,
    )
    if not r.success:
        raise ArithmeticError("integration failed")
    if trace:
        return r.sol(np.linspace(0, z[-1], 4097))[:3].T
    v = r.y[:3, -1]
    flow = values(v, rate)[0]
    diff = r.y[3:, -1].reshape(3, 4)
    J = np.zeros((4, 4))
    J[:3, :3] = diff[:, :3] - np.eye(3)
    J[:3, 3] = flow
    J[3, 0] = 1.0
    return np.r_[v - z[:3], z[0] - BEQ], J, diff


def solve(rate, guess):
    def evaluate(z):
        err, j, _ = return_map(z, rate)
        return err, j

    sol = root(evaluate, guess, jac=True, tol=1.0e-10)
    if (
        np.max(abs(sol.fun)) > 1.0e-8
        or sol.x[-1] < 0.5
        or values(sol.x, rate)[0][0] < 1.0e-4
    ):
        raise ArithmeticError("shooting residual or orientation")
    return sol.x


def trial(rate):
    z = solve(rate, initial(rate))
    err, J, diff = return_map(z, rate)
    eigen = np.sort(abs(np.linalg.eigvals(diff[:, :3])))
    sensitivity = np.linalg.solve(J, -np.r_[diff[:, 3], 0.0])
    step = 1.0e-5
    reference = (solve(rate + step, z) - solve(rate - step, z)) / (2 * step)
    trace = return_map(z, rate, True)
    x, j = np.array([values(s, rate)[2:] for s in trace]).T
    assert abs(eigen[-1] - 1) < 1.0e-6 and eigen[1] < 1
    assert abs(sensitivity[-1] - reference[-1]) < 0.002
    return dict(
        rate=rate,
        start=z[:3].tolist(),
        period=z[-1],
        residual=max(abs(err)),
        min_margin=x.min(),
        max_margin=x.max(),
        min_event=j.min(),
        max_event=j.max(),
        crossings=int(np.count_nonzero(x[:-1] * x[1:] < 0)),
        multipliers=eigen.tolist(),
        period_derivative=sensitivity[-1],
        period_difference=reference[-1],
        wave=np.column_stack((trace[:, 0], x, j))[::32].round(7).tolist(),
    )


if __name__ == "__main__":
    out = []
    for rate in (0.52, 0.45, 0.30, 0.15, 0.06):
        row = trial(rate)
        out.append(row)
        import sys

        print(
            rate,
            row["period"],
            row["min_margin"],
            row["max_event"],
            file=sys.stderr,
            flush=True,
        )
    print(json.dumps(out, allow_nan=False, separators=(",", ":")))
