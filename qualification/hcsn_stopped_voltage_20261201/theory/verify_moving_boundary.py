"""Check crossing probabilities and boundary gradients across two piecewise regimes."""
import json
from math import exp, expm1, inf, log, pi, sqrt

import numpy as np
from scipy.integrate import quad

from he_xiong_reference import Parameters, RolloverCell


def killed_density(cell, x, y, time):
    if min(x, y) <= 0:
        return 0.0
    variance = cell.variance * time
    gaussian = exp(-(y - x - cell.drift * time) ** 2 / (2 * variance)) / sqrt(2 * pi * variance)
    return gaussian * (-expm1(-2 * x * y / variance))


def exact_prob_and_sensitivity(first, second, margin, t1, t2, shift):
    lower = max(0.0, shift)

    def integrate(readout):
        return quad(lambda y: killed_density(first, margin, y, t1) * readout(y - shift),
                    lower, inf, epsabs=2e-12, epsrel=2e-12)[0]

    survival = integrate(lambda z: 1 - second.passage(z, t2))
    # Leibniz's moving-limit term vanishes as S_2(0)=0.
    derivative = integrate(lambda z: -second.passage_gradient(z, t2))
    return 1 - survival, derivative


def bridge_mc(first, second, x, t1, t2, shift, count, seed):
    rng = np.random.default_rng(seed)
    s1, s2 = sqrt(first.variance * t1), sqrt(second.variance * t2)
    y = x + first.drift * t1 + s1 * rng.normal(size=count)
    w = y - shift
    z = w + second.drift * t2 + s2 * rng.normal(size=count)
    live = (y > 0) & (w > 0) & (z > 0)
    survival = np.zeros(count)
    survival[live] = (-np.expm1(-2 * x * y[live] / s1**2)
                      * -np.expm1(-2 * w[live] * z[live] / s2**2))
    return 1 - float(survival.mean()), float(survival.std(ddof=1)) / sqrt(count)


def main():
    first = RolloverCell()
    rows = []
    x, t1, t2 = 0.24, 0.45, 0.55
    npaths = 300000
    for i, (second, shift) in enumerate((
            (first, 0.0),
            (RolloverCell(Parameters(premium=0.02, volatility=0.32)), None),
            (RolloverCell(Parameters(premium=0.004, volatility=0.18)), None),
            (first, 0.18),
            (first, -0.18))):
        if shift is None:
            shift = log(second.boundary / first.boundary)
        p, grad = exact_prob_and_sensitivity(first, second, x, t1, t2, shift)
        h = 1e-5
        fd = (exact_prob_and_sensitivity(first, second, x, t1, t2, shift + h)[0]
              - exact_prob_and_sensitivity(first, second, x, t1, t2, shift - h)[0]) / (2 * h)
        estimate, se = bridge_mc(first, second, x, t1, t2, shift, npaths, 75319 + i)
        restart = 1 - (1 - first.passage(x, t1)) * (1 - second.passage(x - shift, t2))
        if i == 0 and abs(p - first.passage(x, t1 + t2)) > 1e-12:
            raise AssertionError("Constant-regime semigroup property failed.")
        if abs(fd - grad) > 1e-7 or abs(p - estimate) > 4.5 * se:
            raise AssertionError("Boundary gradient or independent Brownian-bridge check failed.")
        rows.append(dict(second_params=vars(second.params), log_boundary_jump=shift,
                         exact_probability=p, bridge_estimate=estimate, bridge_se=se,
                         seed=75319 + i, d_probability_d_jump=grad, gradient_fd=fd,
                         restart_at_initial_margin_probability=restart))
    print(json.dumps(dict(first_params=vars(first.params), initial_margin=x, first_time=t1,
                          second_time=t2, mc_paths=npaths, rows=rows), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
