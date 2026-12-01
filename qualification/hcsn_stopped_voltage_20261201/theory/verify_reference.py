"""Run paper calibration, gradient checks, and an independent renewal simulation."""
import json
from math import exp, expm1, log, sqrt

import numpy as np
from scipy.optimize import brentq

from he_xiong_reference import Parameters, RolloverCell


def paper_calibration():
    rows = []
    for premium, published_bp in ((0.01, 330.0), (0.02, 499.6)):
        c = RolloverCell(Parameters(premium=premium))
        x = log(100 / c.boundary)
        price = c.bond(x)
        m = c.params.maturity

        def yield_residual(yld):
            return c.coupon * (-expm1(-yld * m)) / yld + c.face * exp(-yld * m) - price

        spread = 10000 * (brentq(yield_residual, 0.0001, 1.0) - c.params.rate)
        if abs(spread - published_bp) > 0.5:
            raise AssertionError("Spread outside tolerance for rounded Table I parameters.")
        rows.append(dict(premium=premium, boundary=c.boundary, equity_at_100=c.equity(x),
                         bond_at_100=price, spread_bp=spread, published_bp=published_bp))
    return rows


def check_derivatives():
    c = RolloverCell()
    sample = np.linspace(0.001, 1.0, 100)
    h = 2e-5
    errors = []
    for x in sample:
        finite_difference = (c.equity(x + h) - c.equity(x - h)) / (2 * h)
        errors.append(abs(c.equity_gradient(x) - finite_difference))
    curvature = -2 * c.source(0) / c.variance
    near = c.equity_gradient(1e-6) / 1e-6
    passage_slope = (c.passage(1e-6, 1) - 1) / 1e-6
    if max(errors) > 2e-6 or abs(near / curvature - 1) > 1e-5 or passage_slope >= -1e-3:
        raise AssertionError("Analytic derivatives or boundary behavior departed from expected values.")
    return dict(max_absolute_gradient_error=max(errors), sample_size=len(sample),
                equity_right_curvature=curvature, equity_right_slope_divided_by_margin=near,
                first_passage_right_derivative=passage_slope, first_passage_left_derivative=0)


def simulate_renewal(c, margin, reset, refractory, horizon, count, rng):
    # A process with drift toward the barrier has a Wald hitting time. For
    # positive drift, first draw the eventual-hit indicator; the conditional
    # hitting-time law has the drift sign reversed.
    def hit_times(distance, size):
        if c.drift == 0:
            z = rng.normal(size=size)
            return (distance / c.params.volatility) ** 2 / (z * z)
        times = rng.wald(distance / abs(c.drift), distance**2 / c.variance, size)
        if c.drift > 0:
            times[rng.random(size) > exp(-2 * c.drift * distance / c.variance)] = np.inf
        return times

    tally = np.zeros(count, dtype=int)
    times = hit_times(margin, count)
    while np.any(active := times <= horizon):
        tally[active] += 1
        times[active] += refractory + hit_times(reset, int(active.sum()))
    return float(tally.mean()), float(tally.std(ddof=1) / sqrt(count))


def check_renewal():
    initial, reset, refractory, horizon = 0.04, 0.06, 0.07, 1.0
    rows = []
    for idx, rate in enumerate((0.03, 0.08, 0.12)):
        c = RolloverCell(Parameters(rate=rate))
        n, seed = 200000, 19213 + idx
        exact = c.expected_spikes(initial, horizon, reset, refractory)
        observed, se = simulate_renewal(c, initial, reset, refractory, horizon, n, np.random.default_rng(seed))
        if abs(observed - exact) > 4.5 * se or exact <= 1:
            raise AssertionError("Multi-spike mean outside simulation tolerance.")
        rows.append(dict(rate=rate, log_drift=c.drift, exact_count=exact, simulated_count=observed,
                         standard_error=se, paths=n, seed=seed))
    return dict(initial_margin=initial, reset_margin=reset, refractory=refractory, horizon=horizon, rows=rows)


def check_feedback():
    c = RolloverCell()
    drive, leak, restore, panic = 0.615, 1.0, 0.1, 0.6

    def load(x):
        return leak * x + restore * c.equity(x) / c.boundary + panic * c.first_of_two(x, 1)

    def slope(x):
        return leak + restore * c.equity_gradient(x) / c.boundary + panic * c.first_of_two_gradient(x, 1)

    folds = [brentq(slope, left, right) for left, right in ((0.001, 0.15), (0.15, 0.5))]
    roots = [brentq(lambda x: load(x) - drive, left, right)
             for left, right in zip([0.0, *folds], [*folds, 1.0])]
    eigenvalues = [-slope(x) for x in roots]
    if not (eigenvalues[0] < 0 < eigenvalues[1] and eigenvalues[2] < 0):
        raise AssertionError("Feedback equilibrium stability mismatch.")
    return dict(drive=drive, leak=leak, equity_gain=restore, panic_gain=panic,
                turning_margins=folds, turning_drives=[load(x) for x in folds],
                equilibrium_margins=roots, flow_eigenvalues=eigenvalues)


if __name__ == "__main__":
    print(json.dumps(dict(paper=paper_calibration(), derivatives=check_derivatives(),
                          renewal=check_renewal(), feedback=check_feedback()), indent=2, allow_nan=False))
