"""Independently solve He--Xiong's debt PDE and equity ODE and check a closed form.

Place he_xiong_reference.py beside this script or pass its directory via PYTHONPATH.
Run with Python 3.10+, NumPy, SciPy. No network or random data are required.
"""
from dataclasses import asdict, replace
import json
from math import exp, pi, sqrt
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.sparse import diags
from scipy.sparse.linalg import splu

from he_xiong_reference import Parameters, RolloverCell


def discounted_hit_from_density(margin, horizon, drift, sigma, rate):
    # sqrt(t)=margin/(sigma*z) removes the sharp near-zero density peak.
    lower = margin / (sigma * sqrt(horizon))
    def integrand(z):
        time = (margin / (sigma * z))**2
        standardized = z + drift * margin / (sigma**2 * z)
        return sqrt(2 / pi) * exp(-0.5 * standardized**2 - rate * time)
    return quad(integrand, lower, np.inf, epsabs=5e-14, epsrel=5e-13)[0]


def finite_differences(p, intervals):
    """Returns grid, fitted B, equity, bond. Each RHS is affine in unknown B."""
    face = p.aggregate_face / p.maturity
    coupon = p.annual_coupon / p.maturity
    rate = p.rate + p.premium
    variance = p.volatility**2
    drift = p.rate - p.dividend - variance / 2
    end = max(5, 12 * p.volatility * sqrt(p.maturity) + abs(drift) * p.maturity)
    grid = np.linspace(0, end, intervals+1)
    step = grid[1]
    steps_t = intervals // 2
    dt = p.maturity / steps_t
    lower = variance / (2 * step**2) - drift / (2 * step)
    upper = variance / (2 * step**2) + drift / (2 * step)
    identity = diags([np.ones(intervals-1)], [0], format="csc")
    generator = diags([lower, -variance / step**2-rate, upper],
                      [-1, 0, 1], shape=identity.shape, format="csc")
    solve = splu(identity - dt/2 * generator).solve
    advance = identity + dt/2 * generator
    left = np.array([0, p.recovery / p.maturity])
    far = lambda t: coupon / rate + (face-coupon / rate) * exp(-rate*t)
    sources = np.zeros((intervals-1, 2))
    sources[:, 0] = coupon
    sources[0] += lower * left
    interior = np.zeros_like(sources)
    interior[:, 0] = face
    # Rannacher start handles the incompatible corner at zero remaining maturity.
    for half_step in (1, 2):
        right = interior + dt/2 * sources
        right[-1, 0] += dt/2 * upper * far(half_step * dt/2)
        interior = solve(right)
    for i in range(1, steps_t):
        right = advance @ interior + dt * sources
        right[-1, 0] += dt/2 * upper * (far(i*dt)+far((i+1)*dt))
        interior = solve(right)
    bonds = np.vstack([left, interior, [far(p.maturity), 0]])

    # W=E - B*exp(x) - fixed_cash/r has a decaying homogeneous tail.
    fixed_cash = far(p.maturity) - (1-p.tax)*p.annual_coupon - face
    neg = (-drift-sqrt(drift**2 + 2*variance*p.rate))/variance
    decay = exp(neg*step)
    main = np.full(intervals-1, variance/step**2 + p.rate)
    main[-1] -= upper * decay
    operator = diags([-lower, main, -upper], [-1,0,1], shape=identity.shape, format="csc")
    source = interior.copy()
    source[:, 0] -= far(p.maturity)
    left_w = np.array([-fixed_cash/p.rate, -1])
    source[0] += lower * left_w
    inside = splu(operator).solve(source)
    w = np.vstack([left_w, inside, decay*inside[-1]])
    equity = w + np.column_stack([np.full(len(grid), fixed_cash/p.rate), np.exp(grid)])
    slope = np.array([-25, 48, -36, 16, -3]) @ equity[:5] / (12*step)
    boundary = -slope[0]/slope[1]
    return grid, boundary, equity @ [1,boundary], bonds @ [1,boundary]


def main():
    base = Parameters()
    cases = {
        "table_i": base,
        "zero_premium": replace(base, premium=0),
        "short_maturity": replace(base, maturity=0.25),
        "long_maturity": replace(base, maturity=4),
        "negative_drift_low_recovery": replace(base, volatility=0.5, recovery=0.25),
        "zero_recovery": replace(base, recovery=0),
    }
    report = {}
    for name, p in cases.items():
        cell = RolloverCell(p)
        drift = p.rate - p.dividend - p.volatility**2/2
        passage_error = max(
            abs(discounted_hit_from_density(x,t,drift,p.volatility,q)-cell.passage(x,t,q))
            for x in [0.0003,0.02,0.1,0.45,1.2]
            for t in [0.07,0.5,p.maturity] for q in [0,p.rate+p.premium])
        refinements = []
        for n in [240, 480, 960, 1920]:
            grid,boundary,equity,bond = finite_differences(p,n)
            probe = np.rint(np.linspace(0.005,1.0,125)/grid[1]).astype(int)
            probe = np.unique(probe)
            equity_error = max(abs(equity[i]-cell.equity(grid[i])) for i in probe)
            bond_error = max(abs(bond[i]-cell.bond(grid[i])) for i in probe)
            refinements.append(dict(intervals=n,boundary=boundary,
                                    boundary_abs_error=abs(boundary-cell.boundary),
                                    equity_abs_error=float(equity_error),bond_abs_error=float(bond_error)))
        report[name] = dict(parameters=asdict(p), analytical_boundary=cell.boundary,
                            passage_max_abs_error=passage_error,refinements=refinements)
        assert passage_error < 1e-10
        for quantity in ["boundary_abs_error","equity_abs_error","bond_abs_error"]:
            assert refinements[-1][quantity] < refinements[0][quantity]/15, (name,quantity)
    path = Path(__file__).with_name("finance_pde_results.json")
    path.write_text(json.dumps(report,indent=2)+"\n")
    for name, result in report.items():
        print(name, result["refinements"][-1], result["passage_max_abs_error"])


if __name__ == "__main__":
    main()
