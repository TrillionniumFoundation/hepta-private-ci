"""Endogenous restart: independent pricing, truncated renewal and implicit derivatives."""

import argparse
from pathlib import Path
import json
import numpy as np
from scipy.integrate import quad
from check_nominal import solve, direct
from restart import Start, Renewal, utility, scalar, inverse_fee, participation


def payoff(v, w):
    if not w:
        return max(0.0, v)
    t = max(0, min(v, w))
    return quad(lambda x: max(0.0, v - x), 0, w, points=[t], epsabs=1e-14)[0] / w


def discounted(state):
    d = state.distance
    op = state.contract(0)
    k = op.p.r

    def density(t):
        return (
            d
            / (np.sqrt(2 * np.pi * op.var) * t**1.5)
            * np.exp(-((d + op.mu * t) ** 2) / (2 * op.var * t) - k * t)
        )

    v = quad(density, 0, np.inf, epsabs=1e-13, epsrel=1e-13)[0]
    assert abs(v - np.exp(-op.gamma * d)) < 1e-12
    return v


def example():
    items = [Start(-0.02, 0.19, 0.25), Start(0, 0.21, 0.3), Start(0.02, 0.18, 0.4)]
    return Renewal(items, [[0.12, 0.24, 0.09], [0.14, 0.13, 0.12], [0.11, 0.09, 0.12]])


def pricing(model, c, w, deep=False):
    r, b, n = model.forward(c, w)
    v = model.benefit(c, r)
    deriv = model.sensitivity(c, r, w)
    p = participation(v, w)
    assert np.all(deriv <= 1e-12)
    if not w:
        q, a, num = model.active(c)
        assert np.allclose(r, q, atol=1e-11, rtol=0.0) and abs(b - a).max() < 1e-11
    else:
        num = None
    direct_error = []
    money = []
    validation = []
    times = []
    for i, state in enumerate(model.states):
        op = state.contract(r[i])
        assert abs(model.b0[i] + model.s[i] * r[i] - b[i]) < 1e-14
        # Check the entire interval along the converging sequence using its endpoints.
        source = state.contract(0)
        assert max(op.weight, source.weight) < min(op.cap, source.cap)
        a = direct(op, np.array([state.distance]))
        value = r[i] + a[0, 1] * op.B
        direct_error.append(abs(value - model.a[i] - model.g[i] * r[i]))
        h = discounted(state)
        times.append(h)
        money.append(value - h * r[i])
        if deep:
            z = solve(op)
            assert max(z["face_error"], z["mode_error"], z["slope_error"], *z["spatial"]) < 2e-10
            assert z["ode_error"] < 5e-8
            validation.append(z)

    def uniform(u):
        return np.array([payoff(t, w) for t in u])

    assert max(abs(uniform(v) - r)) < 1e-12
    # Finite renewals with fixed prices and a fixed stopping threshold in every cycle.
    u = np.zeros_like(r)
    history = {}
    for j in range(1, 65):
        u = uniform(model.kernel @ (np.array(money) + times * u) - c)
        if j in (1, 2, 4, 8, 16, 32, 64):
            history[str(j)] = float(max(abs(u - r)))
    assert history["64"] < 1e-11
    fd = []
    for dc in np.eye(len(c)) * 1e-6:
        l = model.forward(c - dc, w, tol=1e-15)[1]
        rr = model.forward(c + dc, w, tol=1e-15)[1]
        fd.append((rr - l) / 2e-6)
    err = float(np.max(abs(deriv - np.array(fd).T)))
    assert err < 1e-7 and max(direct_error) < 1e-10
    if r.min() > 1e-9:
        recovery = float(abs(model.recover_cost(b, w) - c).max())
        assert recovery < 1e-10
    else:
        recovery = None
    return dict(
        width=w,
        cost=c.tolist(),
        reservation=r.tolist(),
        boundary=b.tolist(),
        participation=p.tolist(),
        iterations=n,
        linear_solves=num,
        benefit=v.tolist(),
        jacobian=deriv.tolist(),
        independent=max(direct_error),
        derivative_error=err,
        inverse_error=recovery,
        discounted=times,
        cash=money,
        truncation=history,
        validation=validation,
    )


def grid():
    y = np.linspace(0, 0.999, 65)
    a = np.linspace(-0.1, 0.2, 151)[:, None]
    out = []
    for spread in (0.0, 0.001, 0.025, 0.25):
        r = scalar(a, y, spread)
        err = float(abs(r - utility(a + y * r, spread)).max())
        p = r > 0
        x = a + y * r
        inv = float(abs(inverse_fee(r[p], spread) - x[p]).max())
        assert err < 1e-10 and inv < 1e-10
        out.append(dict(width=spread, n=r.size, bellman=err, inverse=inv))
    return out


def stress():
    rng = np.random.default_rng(3942)
    size = 7
    model = Renewal(
        [
            Start(g, d, 0.2)
            for g, d in zip(np.linspace(-0.02, 0.02, size), np.linspace(0.13, 0.21, size))
        ],
        0.28 * rng.dirichlet(np.full(size, 0.65), size),
    )
    ranges = []
    steps = []
    for _ in range(180):
        c = (model.kernel @ model.a) * rng.uniform(0.25, 1.45, size=size)
        rr, bb, _ = model.forward(c, 0.0)
        r, b, n = model.active(c)
        assert np.allclose(rr, r, rtol=0.0, atol=1e-11) and abs(bb - b).max() < 1e-10
        ranges.append(int((r > 0).sum()))
        steps.append(n)
    assert max(steps) <= size
    return dict(
        samples=len(ranges),
        histogram=np.bincount(ranges, minlength=8).tolist(),
        solves=np.bincount(steps).tolist(),
    )


def failures():
    for run in (
        lambda: Start(0, 0.2, 0),
        lambda: Start(0, 0.2, 0.2).contract(-0.02),
        lambda: Start(0.02, 0.2, 0.2).contract(0.04),
        lambda: scalar(0.01, 1.0, 0.1),
        lambda: participation([0.0], 0.0),
        lambda: inverse_fee([0.0], 0.1),
        lambda: Renewal([Start(0, 0.2, 0.2)], [[1.01]]),
        lambda: Renewal([Start(0, 1, 0.25)], [[1.0]]),
    ):
        try:
            run()
        except ValueError:
            continue
        raise AssertionError("invalid case accepted")
    bad = Start(0, 1, 0.25)
    t = bad.discount * bad.carry
    cost = bad.discount * bad.intercept
    assert t > 1 and cost > 0.1
    # At cost above this intercept, both 0 and .02 clear with valid profiles.
    c = cost + (t - 1) * 0.02
    for r in [0.0, 0.02]:
        op = bad.contract(r)
        val = r + op.moments(0, bad.distance)[1] * op.B
        assert abs(r - max(0, bad.discount * val - c)) < 1e-12
    return dict(feedback=t, indifference=cost, two_solutions_cost=c, solutions=[0.0, 0.02])


def run(full):
    model = example()
    rows = []
    for c in (np.array([0.005, 0.009, 0.009]), np.array([0.006, 0.023, 0.019])):
        for w in (0.0, 0.012, 0.025):
            rows.append(pricing(model, c, w, full))
    return dict(
        slope=model.s.tolist(),
        base=model.b0.tolist(),
        intercept=model.a.tolist(),
        carry=model.g.tolist(),
        factor=model.factor,
        grid=grid(),
        rows=rows,
        stress=stress(),
        counter=failures(),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--full", action="store_true")
    args = ap.parse_args()
    doc = run(args.save or args.full)
    out = Path("restart.json")
    text = json.dumps(doc, allow_nan=False, indent=2) + "\n"
    if args.save:
        out.write_text(text)
    else:
        prior = json.loads(out.read_text())
        assert prior["stress"] == doc["stress"] and len(prior["rows"]) == len(doc["rows"])
        for key in ("slope", "base", "intercept", "carry", "factor"):
            assert np.allclose(prior[key], doc[key], atol=1e-12, rtol=1e-12)
        for row, old in zip(doc["rows"], prior["rows"]):
            assert len(old["validation"]) == 3
            for key in (
                "reservation",
                "boundary",
                "jacobian",
                "benefit",
                "discounted",
                "cash",
                "participation",
            ):
                assert np.allclose(row[key], old[key], atol=1e-11, rtol=1e-11)
            for v in old["validation"]:
                assert (
                    max(v["mode_error"], v["slope_error"], *v["spatial"]) < 2e-10
                    and v["ode_error"] < 5e-8
                )
    print(doc["counter"], doc["stress"])
    for v in doc["rows"]:
        print(v["width"], v["boundary"], v["derivative_error"], v["truncation"]["32"])
