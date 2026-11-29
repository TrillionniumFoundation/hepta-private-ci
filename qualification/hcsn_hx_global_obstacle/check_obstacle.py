"""Cross-check the sufficient-domain proof against the pinned HX equation (12)/(A7).

Run with --reference pointing to the exact reference file identified in REPORT.md.
This program only claims regular-parameter, binary64 numerical comparisons.
"""

import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.special import erfcx, ndtr


SOURCE_SHA256 = "3a7d8530e964885321669a8ae750b756968c42311a1d5e16e71493a786d7bf06"


def reference_module(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("reference source hash disagrees with pinned revision")
    spec = importlib.util.spec_from_file_location("hx_reference", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def coefficients(contract):
    """Integrate the Laplace-weighted first-hit density in time after t=u**2."""
    sigma = contract.volatility
    mu = contract.rate - contract.payout - sigma**2 / 2
    root = math.sqrt(mu * mu + 2 * contract.rate * sigma**2)
    eta = 2 * contract.rate / (root + mu)
    q = contract.q
    end = math.sqrt(contract.maturity)

    def density(u):
        beta = root * u / sigma
        gaussian = math.exp(-0.5 * (mu * u / sigma) ** 2)
        moment = 1 - beta * math.sqrt(math.pi / 2) * erfcx(beta / math.sqrt(2))
        return sigma * math.sqrt(2 / math.pi) * gaussian * moment

    def integrate(integrand):
        return quad(integrand, 0, end, epsabs=2e-13, epsrel=2e-13)[0]

    hit = integrate(density)
    discounted_hit = integrate(lambda u: math.exp(-q * u * u) * density(u))
    survivor_pv = math.exp(-q * contract.maturity) * (1 / eta - hit)
    coupon_pv = (1 / eta - survivor_pv - discounted_hit) / q
    new_bond_pv = contract.per_bond_principal * survivor_pv + contract.per_bond_coupon * coupon_pv
    # Equivalent to payout/(eta - 1), with much smaller cancellation at tiny payout.
    asset_coefficient = (root + mu + sigma**2) / 2
    principal_cost = (1 - contract.tax_shield) * contract.coupon + contract.per_bond_principal
    numerator = principal_cost / eta - new_bond_pv
    return float(asset_coefficient), float(numerator), float(discounted_hit)


def observe(hx, contract):
    a, numerator, discounted_hit = coefficients(contract)
    b = numerator / (a + contract.recovery * discounted_hit / contract.maturity)
    upstream_b = hx.boundary(contract)
    recovery_cash = contract.recovery * b / contract.maturity
    p, c = contract.per_bond_principal, contract.per_bond_coupon
    recovery_cap = min(p, c / contract.q)
    cost = (1 - contract.tax_shield) * contract.coupon + p
    boundary_flow = contract.payout * b + recovery_cash - cost
    # The grid checks code and catches counterexamples. The proof covers the continuum.
    grid = np.geomspace(1.001, 8.0, 81)
    equity = np.array([hx.equity_closed(contract, float(mult * upstream_b), upstream_b) for mult in grid])
    margin = math.log(1.01)
    sigma = contract.volatility
    duration = contract.maturity
    drift = contract.rate - contract.payout - sigma**2 / 2
    u = drift * math.sqrt(duration) / sigma
    right_risk_slope = -2 * math.exp(-u * u / 2) / math.sqrt(2 * math.pi * duration) / sigma
    right_risk_slope -= 2 * drift / sigma**2 * ndtr(u)
    dx = 0.00001
    risk_difference = (hx.default_probability(contract, upstream_b * math.exp(dx), duration, upstream_b) - 1) / dx
    return {
        "boundary": b,
        "equation_12_boundary": upstream_b,
        "recovery_per_bond": recovery_cash,
        "recovery_cap": recovery_cap,
        "sufficient_domain": recovery_cash <= recovery_cap,
        "flow_at_boundary": boundary_flow,
        "first_equity_at_ratio_1p01": hx.equity_closed(contract, upstream_b * math.exp(margin), upstream_b),
        "minimum_equity_on_grid": float(np.min(equity)),
        "first_passage_right_log_margin_slope": float(right_risk_slope),
        "first_passage_right_difference": float(risk_difference),
    }


def summarize(hx):
    contracts = [
        hx.HX(payout=delta, maturity=m, volatility=sigma, recovery=alpha, sale_fraction=hazard)
        for delta, m, sigma, alpha, hazard in itertools.product(
            (0.01, 0.03), (0.5, 2.0, 5.0), (0.15, 0.25), (0.25, 0.6, 0.95), (0.0, 0.015, 0.2)
        )
    ]
    rows = [observe(hx, contract) for contract in contracts]
    admitted = [row for row in rows if row["sufficient_domain"]]
    others = [row for row in rows if not row["sufficient_domain"]]
    boundary_error = max(abs(row["boundary"] / row["equation_12_boundary"] - 1) for row in rows)
    slope_error = max(abs(row["first_passage_right_log_margin_slope"] - row["first_passage_right_difference"])
                      for row in rows)

    # Exercise the smooth interior reparameterization without a min or a tie rule.
    calibration_rows = []
    for contract, logit in itertools.product(contracts[::3], (-5, 0, 5)):
        a, numerator, g = coefficients(contract)
        cap_alpha = numerator / (contract.maturity * a + g)
        harmonic_cap = 1 / (1 / contract.per_bond_principal + contract.q / contract.per_bond_coupon + 1 / cap_alpha)
        cash = harmonic_cap / (1 + math.exp(-logit))
        boundary = (numerator - cash * g) / a
        alpha = contract.maturity * cash / boundary
        reparameterized = hx.HX(**{**vars(contract), "recovery": alpha})
        fitted = hx.boundary(reparameterized)
        calibration_rows.append((alpha, abs(fitted / boundary - 1), cash))
        assert 0 < alpha < 1 and 0 < cash < min(contract.per_bond_principal, contract.per_bond_coupon / contract.q)

    nominal = observe(hx, hx.HX())
    counterexample = observe(hx, hx.HX(sale_fraction=0.2))
    assert boundary_error < 1e-11
    assert all(row["flow_at_boundary"] < 0 and row["minimum_equity_on_grid"] > 0 for row in admitted)
    assert slope_error < 0.003
    assert nominal["sufficient_domain"] and not counterexample["sufficient_domain"]
    assert counterexample["first_equity_at_ratio_1p01"] < 0
    assert max(row[1] for row in calibration_rows) < 1e-11
    return {
        "reference_sha256": SOURCE_SHA256,
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "regular_grid_contracts": len(rows),
        "equity_points_per_contract": 81,
        "equation_12_max_relative_error": boundary_error,
        "admitted_count": len(admitted),
        "admitted_minimum_equity_on_grid": min(row["minimum_equity_on_grid"] for row in admitted),
        "outside_count": len(others),
        "outside_with_negative_grid_equity": sum(row["minimum_equity_on_grid"] < 0 for row in others),
        "right_slope_max_one_sided_difference_error": slope_error,
        "reparameterized_contracts": len(calibration_rows),
        "reparameterized_eq12_max_relative_error": max(row[1] for row in calibration_rows),
        "nominal": nominal,
        "previous_counterexample": counterexample,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(summarize(reference_module(args.reference)), allow_nan=False, indent=2) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        args.output.write_text(encoded, encoding="utf-8")


if __name__ == "__main__":
    main()
