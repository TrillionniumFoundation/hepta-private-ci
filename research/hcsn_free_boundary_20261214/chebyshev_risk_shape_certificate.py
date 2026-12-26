"""Exact risk value/slope bounds for the original frozen coefficient table.

All bounds concern the exact real function defined by stored binary64 numbers,
not approximation to finance or floating-point execution of that function.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from math import comb
from pathlib import Path
import platform
import time


HERE = Path(__file__).resolve().parent
TABLE_SHA256 = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"
MAX_SUBDIVISION_DEPTH = 6


def witness(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def bernstein(coefficients):
    degree = len(coefficients)-1
    return [sum((coefficients[k]*Fraction(comb(i, k), comb(degree, k))
                 for k in range(i+1)), Fraction(0)) for i in range(degree+1)]


def split(coefficients):
    """Exact de Casteljau subdivision of one Bernstein row at its midpoint."""
    levels = [coefficients]
    while len(levels[-1]) > 1:
        old = levels[-1]
        levels.append([(old[i]+old[i+1])/2 for i in range(len(old)-1)])
    return [row[0] for row in levels], [row[-1] for row in levels][::-1]


def chebyshev_bernstein_bounds(rows):
    variation = sum((max(map(abs, row)) for row in rows[1:]), Fraction(0))
    return min(rows[0])-variation, max(rows[0])+variation


def positive_cells(risk_rows, slope_rows):
    pending = [(Fraction(0), Fraction(1), risk_rows, slope_rows, 0)]
    accepted = []
    while pending:
        lo, hi, risk, slope, depth = pending.pop()
        rl, ru = chebyshev_bernstein_bounds(risk)
        dl, du = chebyshev_bernstein_bounds(slope)
        checks = {"R_strictly_positive": rl > 0,
                  "R_strictly_below_one": ru < 1,
                  "R_x_strictly_negative": du < 0}
        passed = all(checks.values())
        if passed or depth == MAX_SUBDIVISION_DEPTH:
            accepted.append({"u_lower": lo, "u_upper": hi, "depth": depth,
                             "R_lower": rl, "R_upper": ru,
                             "R_x_lower": dl, "R_x_upper": du,
                             "checks": checks, "proved": passed})
        else:
            rr, dd = [split(row) for row in risk], [split(row) for row in slope]
            mid = (lo+hi)/2
            pending.append((mid, hi, [v[1] for v in rr], [v[1] for v in dd], depth+1))
            pending.append((lo, mid, [v[0] for v in rr], [v[0] for v in dd], depth+1))
    accepted.sort(key=lambda cell: cell["u_lower"])
    if not (accepted[0]["u_lower"] == 0 and accepted[-1]["u_upper"] == 1
            and all(a["u_upper"] == b["u_lower"]
                    for a, b in zip(accepted[:-1], accepted[1:]))):
        raise ArithmeticError("positive interval coverage is incomplete")
    return accepted


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain earlier results")
    started = time.perf_counter()
    table = HERE / "liquidity_field_table_v1.json"
    raw = table.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_SHA256:
        raise ValueError("frozen table identity mismatch")
    doc = json.loads(raw)
    if not (doc["coefficient_shape"] == [7, 64]
            and doc["columns"] == {"b": [0, 1], "rho": [1, 2], "P": [2, 33], "Q": [33, 64]}
            and doc["liquidity_degree"] == 6 and doc["state_degree"] == 32):
        raise ValueError("unexpected polynomial layout")
    q = Fraction.from_float
    coefficients = [[q(value) for value in row] for row in doc["chebyshev_coefficients"]]
    lo, hi = map(q, doc["liquidity_bounds"])
    mid, half, scale = map(q, (doc["liquidity_mid"], doc["liquidity_half"], doc["state_scale"]))
    xmin, xmax = map(lambda value: q(float(value)), doc["margin_bounds"])
    tmin, tmax = (lo-mid)/half, (hi-mid)/half
    if not (half > 0 and scale > 0 and -1 <= tmin < tmax <= 1
            and xmin == -1 and xmax == scale):
        raise ValueError("unsupported exact parameter/state normalization")

    rho = [row[1] for row in coefficients]
    rho_variation = sum(map(abs, rho[1:]), Fraction(0))
    rho_lower, rho_upper = rho[0]-rho_variation, rho[0]+rho_variation
    risk_power, slope_power = [], []
    for j, row in enumerate(coefficients):
        # x=L*u: use exact L^2, never the separately rounded binary64 0.09.
        risk = [Fraction(int(j == 0))-rho[j], -scale*rho[j]]
        risk.extend(scale*scale*value for value in row[33:64])
        slope = [(k+1)*risk[k+1]/scale for k in range(32)]
        if risk[0] != Fraction(int(j == 0))-rho[j] or slope[0] != -rho[j]:
            raise ArithmeticError("contact identities changed")
        risk_power.append(risk)
        slope_power.append(slope)
    risk_bernstein = [bernstein(row) for row in risk_power]
    slope_bernstein = [bernstein(row) for row in slope_power]
    # This derivative representation is independently equivalent at every coefficient.
    derivative_identity = all(
        slope_bernstein[j][i] == 32*(risk_bernstein[j][i+1]-risk_bernstein[j][i])/scale
        for j in range(7) for i in range(32))
    if not derivative_identity:
        raise ArithmeticError("power/Bernstein derivative identity failed")
    cells = positive_cells(risk_bernstein, slope_bernstein)
    positive = {
        "R_lower": min(cell["R_lower"] for cell in cells),
        "R_upper": max(cell["R_upper"] for cell in cells),
        "R_x_lower": min(cell["R_x_lower"] for cell in cells),
        "R_x_upper": max(cell["R_x_upper"] for cell in cells),
    }
    # For -1<=x<=0: 1/3<exp(x)<=1, from exp(1)<3 and monotonicity.
    # exp(1)=2+sum(n>=2,1/n!)<2+sum(n>=2,1/2^(n-1))=3.
    negative = {"R_lower": 1-rho_upper, "R_upper": 1-rho_lower/3,
                "R_x_lower": -rho_upper, "R_x_upper": -rho_lower/3}
    global_bounds = {key: (min if key.endswith("lower") else max)(positive[key], negative[key])
                     for key in positive}
    checks = {
        "rho_strictly_between_zero_and_one": 0 < rho_lower <= rho_upper < 1,
        "all_positive_cells_certified": all(cell["proved"] for cell in cells),
        "positive_cells_cover_entire_unit_interval": True,
        "full_R_strictly_positive": global_bounds["R_lower"] > 0,
        "full_R_strictly_below_one": global_bounds["R_upper"] < 1,
        "full_R_x_strictly_negative": global_bounds["R_x_upper"] < 0,
        "exact_power_and_Bernstein_derivative_identity": derivative_identity,
    }
    report = {
        "schema": "hcsn-chebyshev-risk-shape-exact-certificate-v1",
        "status": "pass" if all(checks.values()) else "inconclusive",
        "checks": checks,
        "sources": {table.name: TABLE_SHA256,
                    Path(__file__).name: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "domain": {"liquidity_lower": witness(lo), "liquidity_upper": witness(hi),
                   "t_lower": witness(tmin), "t_upper": witness(tmax),
                   "margin_lower": witness(xmin), "margin_upper": witness(xmax),
                   "state_scale": witness(scale)},
        "rho_bounds": {"lower": witness(rho_lower), "upper": witness(rho_upper)},
        "positive_bounds": {k: witness(v) for k, v in positive.items()},
        "negative_bounds": {k: witness(v) for k, v in negative.items()},
        "full_bounds": {k: witness(v) for k, v in global_bounds.items()},
        "positive_cells": [{k: witness(v) if isinstance(v, Fraction) else v
                            for k, v in cell.items()} for cell in cells],
        "subdivision": {"maximum_allowed_depth": MAX_SUBDIVISION_DEPTH,
                        "used_maximum_depth": max(cell["depth"] for cell in cells),
                        "number_of_final_cells": len(cells)},
        "analytic_negative_bound": "For finite x in [-1,0], 1/3<exp(x)<=1. Therefore 1-rho_upper<=R<1-rho_lower/3 and -rho_upper<=R_x<-rho_lower/3.",
        "contact": "Both sides have R(ell,0)=1-rho(ell), R_x(ell,0)=-rho(ell), and R_ell(ell,0)=-rho_ell(ell).",
        "arithmetic": "Python integers/Fraction only in all bounds; no transcendental evaluations; decimal displays are not proof endpoints.",
        "scope": {"exact_frozen_approximate_operator": True,
                  "uniform_approximation_to_finance": False,
                  "floating_point_execution_error_bound": False,
                  "trajectory_or_network_stability": False},
        "inconclusive_does_not_mean_counterexample": True,
        "runtime": {"python": platform.python_version(), "seconds": time.perf_counter()-started},
    }
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "checks": checks,
                      "full_bounds_display_only": {k: float(v) for k, v in global_bounds.items()},
                      "positive_bounds_display_only": {k: float(v) for k, v in positive.items()},
                      "subdivision": report["subdivision"]}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
