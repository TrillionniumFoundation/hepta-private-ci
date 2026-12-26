"""Bounded local stability study for the clean four-state boundary wire.

The proof uses outward-rounded rational intervals, including a Taylor remainder
for tanh. Floating eigenvalues and the actual prototype are separate checks.
This does not assert a nonlinear limit cycle or a refractory interval.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from causal_network import AugmentedFlow, source_manifest


class Interval:
    bits = 192

    def __init__(self, lower, upper=None):
        if isinstance(lower, Interval) and upper is None:
            self.lo, self.hi = lower.lo, lower.hi
            return
        low, high = F(lower), F(lower if upper is None else upper)
        if low > high:
            raise ValueError("reversed rational interval")
        scale = 1 << self.bits
        self.lo = F((low.numerator * scale) // low.denominator, scale)
        self.hi = F(-((-high.numerator * scale) // high.denominator), scale)

    def __add__(self, other):
        other = Interval(other)
        return Interval(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-Interval(other))

    def __rsub__(self, other):
        return Interval(other) - self

    def __mul__(self, other):
        other = Interval(other)
        terms = [a * b for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return Interval(min(terms), max(terms))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = Interval(other)
        if other.lo <= 0 <= other.hi:
            raise ZeroDivisionError("interval divisor contains zero")
        return self * Interval(1 / other.hi, 1 / other.lo)

    def __rtruediv__(self, other):
        return Interval(other) / self

    def __pow__(self, exponent):
        if not isinstance(exponent, int) or exponent < 0:
            raise ValueError("nonnegative integer power")
        answer = Interval(1)
        for _ in range(exponent):
            answer = answer * self
        return answer

    def sign(self):
        return 1 if self.lo > 0 else -1 if self.hi < 0 else 0

    def midpoint(self):
        return float((self.lo + self.hi) / 2)

    def encode(self):
        return {"lower_fraction": str(self.lo), "upper_fraction": str(self.hi),
                "display_only": [float(self.lo), float(self.hi)]}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def positive_exp_interval(argument, degree):
    """S_N <= exp(a) <= S_N + next_term/(1-a/(N+2)), a>=0."""
    argument = F(argument)
    if not 0 <= argument < degree + 2:
        raise ValueError("positive Taylor remainder contract")
    term, total = F(1), F(1)
    for j in range(1, degree + 1):
        term = term * argument / j
        total += term
    following = term * argument / (degree + 1)
    remainder = following / (1 - argument / (degree + 2))
    return Interval(total, total + remainder)


def polyval(coefficients, value):
    result = Interval(0)
    for coefficient in reversed(coefficients):
        result = result * value + coefficient
    return result


def polynomial_add(left, right):
    count = max(len(left), len(right))
    return [(left[i] if i < len(left) else Interval(0))
            + (right[i] if i < len(right) else Interval(0)) for i in range(count)]


def polynomial_multiply(left, right):
    out = [Interval(0) for _ in range(len(left) + len(right) - 1)]
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            out[i+j] = out[i+j] + a*b
    return out


def point_channels(table, protocol):
    x = F(protocol["equilibrium_margin"])
    z = 2 * x
    amplitude = F(protocol["amplitude"])
    exponential = positive_exp_interval(2*z, protocol["proof_arithmetic"]["exp_series_degree"])
    tangent = (exponential - 1) / (exponential + 1)
    sech2 = 1 - tangent*tangent
    ell_z = amplitude * sech2
    half, scale = F(table["liquidity_half"]), F(table["state_scale"])
    coordinate = amplitude * tangent / half
    values, derivatives = [Interval(1), coordinate], [Interval(0), Interval(1)]
    for _ in range(2, len(table["chebyshev_coefficients"])):
        derivatives.append(2*values[-1] + 2*coordinate*derivatives[-1] - derivatives[-2])
        values.append(2*coordinate*values[-1] - values[-2])
    rows = [[F(value) for value in row] for row in table["chebyshev_coefficients"]]
    coefficients = [sum((row[j]*values[k] for k, row in enumerate(rows)), Interval(0))
                    for j in range(64)]
    ell_derivatives = [sum((row[j]*derivatives[k] for k, row in enumerate(rows)), Interval(0))/half
                       for j in range(64)]
    rho, pr, qr = coefficients[1], coefficients[2:33], coefficients[33:64]
    u = Interval(x/scale)
    call = x*x*polyval(pr, u)
    risk = 1-rho*(1+x)+x*x*polyval(qr, u)
    rx = -rho+2*x*polyval(qr, u)+x*x/scale*polyval(
        [j*qr[j] for j in range(1, len(qr))], u)
    risk_ell = -ell_derivatives[1]*(1+x)+x*x*polyval(ell_derivatives[33:64], u)
    result = {"call": call, "risk": risk, "risk_x": rx,
              "risk_z": risk_ell*ell_z, "boundary_z": ell_derivatives[0]*ell_z,
              "K": 1+F(.25)*call/(1+call), "tanh_z": tangent}
    if not all(result[k].sign() > 0 for k in ("call", "risk", "boundary_z", "K")):
        raise ValueError("point channel signs not established")
    return result


def coefficients(channels, eta, ratio, gain):
    eta, ratio, gain = Interval(eta), Interval(ratio), Interval(gain)
    epsilon, g = Interval(.03), Interval(1.62)
    alpha = eta*ratio
    a = -channels["K"]-g*channels["risk_x"]-2*eta*channels["boundary_z"]
    b = -g*channels["risk_z"]+eta*channels["boundary_z"]
    p, q = epsilon*g*channels["risk_x"], epsilon*g*channels["risk_z"]
    c1 = epsilon+eta-a
    c2 = eta*epsilon-a*(epsilon+eta)-p-2*eta*b
    # Exact equilibrium algebra gives c3=eta*epsilon*H'(d)=eta*epsilon*K.
    c3 = eta*epsilon*channels["K"]
    a1 = c1+alpha
    a2 = c2+alpha*(c1-gain)
    a3 = c3+alpha*(c2-gain*(epsilon+eta))
    a4 = alpha*eta*epsilon*(channels["K"]-gain)
    delta2 = a1*a2-a3
    delta3 = a1*a2*a3-a3*a3-a1*a1*a4
    return dict(a=a, b=b, p=p, q=q, c1=c1, c2=c2, c3=c3,
                alpha=alpha, a1=a1, a2=a2, a3=a3, a4=a4,
                delta2=delta2, delta3=delta3)


def hurwitz_gain_polynomial(channels, eta, ratio):
    base = coefficients(channels, eta, ratio, 0)
    a1, alpha = base["a1"], base["alpha"]
    a2 = [base["a2"], -alpha]
    a3 = [base["a3"], -alpha*(F(.03)+F(eta))]
    a4 = [base["a4"], -alpha*F(.03)*F(eta)]
    first = [a1*v for v in polynomial_multiply(a2, a3)]
    second = [-v for v in polynomial_multiply(a3, a3)]
    third = [-a1*a1*v for v in a4]
    return polynomial_add(polynomial_add(first, second), third)


def matrix_formula(channels, eta, ratio, gain):
    c = coefficients(channels, eta, ratio, gain)
    a, b, p, q, alpha = [c[k].midpoint() for k in ("a", "b", "p", "q", "alpha")]
    return np.array([[a, 1, b+gain*ratio/2, gain*(1-ratio)/2],
                     [p, -.03, q, 0], [2*eta, 0, -eta, 0], [0, 0, alpha, -alpha]])


def checked_case(model, channels, protocol, eta, ratio, gain):
    c = coefficients(channels, eta, ratio, gain)
    column = [Interval(1), c["a1"], c["delta2"]/c["a1"],
              c["delta3"]/c["delta2"], c["a4"]]
    signs = [value.sign() for value in column]
    if 0 in signs:
        raise ValueError("listed case has an unresolved Routh sign")
    changes = sum(a != b for a, b in zip(signs, signs[1:]))
    matrix = matrix_formula(channels, eta, ratio, gain)
    eigenvalues = np.linalg.eigvals(matrix)
    polynomial = np.array([1.]+[c[k].midpoint() for k in ("a1", "a2", "a3", "a4")])
    x, amplitude = protocol["equilibrium_margin"], protocol["amplitude"]
    state = np.array([x, F(1.62)*channels["risk"].midpoint(), 2*x, 2*x], dtype=np.float64)
    theta = np.array([gain, eta, amplitude, ratio], dtype=np.float64)
    actual_f, actual_j, _ = model.local_derivatives(state, theta, -gain*x)
    metrics = {
        "actual_static_rhs_max_abs": float(np.max(np.abs(actual_f))),
        "actual_vs_formula_jacobian_max_abs": float(np.max(np.abs(actual_j-matrix))),
        "characteristic_coefficient_error": float(np.max(np.abs(np.poly(matrix)-polynomial))),
    }
    checks = {key: value <= protocol["budgets"][key] for key, value in metrics.items()}
    checks["rational_routh_matches_numeric_rhp_count"] = bool(changes == sum(value.real > 1e-8 for value in eigenvalues))
    positive_coefficients = all(c[key].sign() > 0 for key in ("a1", "a2", "a3", "a4"))
    return {"eta": eta, "receiver_ratio": ratio, "gain": gain, "drive": -gain*x,
            "equilibrium_numeric_state": state.tolist(), "jacobian": matrix.tolist(),
            "characteristic_coefficients": polynomial.tolist(),
            "eigenvalues": [[float(v.real), float(v.imag)] for v in eigenvalues],
            "rational_hurwitz": {key: c[key].encode() for key in ("a1", "a2", "a3", "a4", "delta2", "delta3")},
            "routh_first_column_signs": signs, "proved_rhp_root_count": changes,
            "proved_locally_asymptotically_stable": changes == 0,
            "proved_oscillatory_instability": changes == 2 and positive_coefficients,
            "metrics": metrics, "checks": checks, "pass": bool(all(checks.values()))}


def enclose_candidate(channels, protocol, eta, ratio, candidate, polynomial):
    controls = protocol["proof_arithmetic"]
    domain_low, domain_high = map(F, protocol["gain_domain"])
    width = F(controls["initial_bracket_half_width"])
    lower, upper = max(domain_low, F(candidate)-width), min(domain_high, F(candidate)+width)
    fl, fu = polyval(polynomial, Interval(lower)), polyval(polynomial, Interval(upper))
    if fl.sign()*fu.sign() != -1:
        return {"candidate": candidate, "proved": False, "reason": "initial sign bracket not established"}
    for iteration in range(controls["maximum_bisections"]):
        if upper-lower <= F(controls["root_width_target"]):
            break
        midpoint = (lower+upper)/2
        fm = polyval(polynomial, Interval(midpoint))
        if fm.sign() == 0:
            return {"candidate": candidate, "proved": False, "reason": "midpoint sign unresolved"}
        if fm.sign() == fl.sign():
            lower, fl = midpoint, fm
        else:
            upper, fu = midpoint, fm
    root = Interval(lower, upper)
    c = coefficients(channels, eta, ratio, root)
    derivative = polynomial[1]+2*polynomial[2]*root
    omega2 = c["a3"]/c["a1"]
    remaining_constant = c["a4"]/omega2
    eps_eta = F(.03)+F(eta)
    real_slope = c["alpha"]*(
        -c["a1"]*(F(.03)*F(eta)-omega2)
        +eps_eta*(remaining_constant-omega2)) / (
            2*(c["a1"]*c["a1"]*omega2+(remaining_constant-omega2)**2))
    conditions = {
        "root_width": upper-lower <= F(controls["root_width_target"]),
        "opposite_endpoint_signs": fl.sign()*fu.sign() == -1,
        "unique_root_in_bracket": derivative.sign() != 0,
        "positive_a1_a2_a3_a4_delta2": all(c[key].sign() > 0 for key in ("a1", "a2", "a3", "a4", "delta2")),
        "positive_frequency_squared": omega2.sign() > 0,
        "remaining_quadratic_stable": remaining_constant.sign() > 0 and c["a1"].sign() > 0,
        "transverse_pair_crossing": real_slope.sign() != 0,
    }
    center = root.midpoint()
    matrix = matrix_formula(channels, eta, ratio, center)
    eigenvalues = np.linalg.eigvals(matrix)
    pair = sorted(eigenvalues, key=lambda value: abs(value.real))[:2]
    center_poly = coefficients(channels, eta, ratio, center)
    equation_residual = center_poly["delta3"].midpoint()
    metrics = {"root_imaginary_pair_real_part_max_abs": max(abs(float(v.real)) for v in pair),
               "root_equation_residual_max_abs": abs(equation_residual)}
    numeric_checks = {key: value <= protocol["budgets"][key] for key, value in metrics.items()}
    offset = controls["numerical_side_offset"]
    sides = []
    for side in (-1, 1):
        value = center+side*offset
        if protocol["gain_domain"][0] <= value <= protocol["gain_domain"][1]:
            ev = np.linalg.eigvals(matrix_formula(channels, eta, ratio, value))
            sides.append({"gain": value, "eigenvalues": [[float(z.real), float(z.imag)] for z in ev]})
    return {"candidate": candidate, "proved": bool(all(conditions.values())),
            "root_interval": root.encode(), "bisections": iteration,
            "third_hurwitz_derivative": derivative.encode(), "frequency_squared": omega2.encode(),
            "real_eigenvalue_derivative_wrt_gain": real_slope.encode(),
            "conditions": conditions, "numeric_eigenvalues_at_midpoint": [[float(z.real), float(z.imag)] for z in eigenvalues],
            "metrics": metrics, "numeric_checks": numeric_checks, "numeric_sides": sides,
            "nonlinear_cycle_proven": False, "first_lyapunov_coefficient_computed": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a new output path is required")
    started = time.perf_counter()
    protocol_path = HERE/"causal_linearization_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["dependency_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen dependency changed: "+name)
    Interval.bits = protocol["proof_arithmetic"]["interval_fraction_bits"]
    table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
    channels = point_channels(table, protocol)
    model = AugmentedFlow(protocol["graph"])
    cases = [checked_case(model, channels, protocol, .7, ratio, gain)
             for ratio in protocol["receiver_ratios_at_eta_0_7"] for gain in protocol["gain_cases"]]
    for case in protocol["extra_rate_cases"]:
        cases.append(checked_case(model, channels, protocol, case["eta"], case["receiver_ratio"], case["gain"]))
    families = []
    for family in protocol["continuous_gain_families"]:
        eta, ratio = family["eta"], family["receiver_ratio"]
        polynomial = hurwitz_gain_polynomial(channels, eta, ratio)
        numeric_roots = np.roots([value.midpoint() for value in reversed(polynomial)])
        candidates = [float(value.real) for value in numeric_roots if np.isreal(value)
                      and protocol["gain_domain"][0] < value.real < protocol["gain_domain"][1]]
        enclosures = [enclose_candidate(channels, protocol, eta, ratio, value, polynomial) for value in candidates]
        families.append({"eta": eta, "receiver_ratio": ratio,
                         "hurwitz_polynomial_ascending": [value.encode() for value in polynomial],
                         "all_numeric_quadratic_roots": [[float(z.real), float(z.imag)] for z in numeric_roots],
                         "in_domain_candidates": enclosures})
    candidates = [candidate for family in families for candidate in family["in_domain_candidates"]]
    checks = {"all_listed_cases": all(case["pass"] for case in cases),
              "all_candidate_roots_enclosed": all(candidate["proved"] for candidate in candidates),
              "all_candidate_numeric_checks": all(all(candidate.get("numeric_checks", {}).values()) for candidate in candidates)}
    result = {"schema": "hepta-hcsn-causal-linearization-result-v1", "protocol": protocol,
              "protocol_sha256": sha(protocol_path), "probe_sha256": sha(Path(__file__)),
              "network_sources": source_manifest(), "channel_intervals": {key: value.encode() for key, value in channels.items()},
              "cases": cases, "gain_families": families, "checks": checks, "pass": bool(all(checks.values())),
              "elapsed_seconds": time.perf_counter()-started, "device": "CPU",
              "scope": protocol["scope"], "nonlinear_periodic_orbit_proven": False,
              "uniform_all_parameter_stability_claimed": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"pass": result["pass"], "case_rhp_counts": [case["proved_rhp_root_count"] for case in cases],
                      "spectral_crossings": [{"eta": family["eta"], "ratio": family["receiver_ratio"],
                        "roots": [c.get("root_interval", {}) for c in family["in_domain_candidates"]]} for family in families],
                      "elapsed_seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
