"""Single-family Hopf coefficient with exact interval and independent mp checks."""

import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from math import comb, isqrt
from pathlib import Path
import time

import mpmath as mp

from causal_linearization_probe import (
    Interval as I, coefficients, point_channels, positive_exp_interval,
    polyval, sha,
)


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def interval_sqrt(value):
    value = I(value)
    if value.lo < 0:
        raise ValueError("negative square-root interval")
    scale = 1 << I.bits
    low = value.lo * scale * scale
    high = value.hi * scale * scale
    low_integer = low.numerator // low.denominator
    high_integer = -((-high.numerator) // high.denominator)
    lower = isqrt(low_integer)
    upper = isqrt(high_integer)
    if upper * upper < high_integer:
        upper += 1
    return I(F(lower, scale), F(upper, scale))


class ComplexInterval:
    def __init__(self, real=0, imaginary=0):
        if isinstance(real, ComplexInterval):
            self.re, self.im = real.re, real.im
        else:
            self.re, self.im = I(real), I(imaginary)

    def __add__(self, other):
        other = ComplexInterval(other)
        return ComplexInterval(self.re+other.re, self.im+other.im)

    __radd__ = __add__

    def __neg__(self):
        return ComplexInterval(-self.re, -self.im)

    def __sub__(self, other):
        return self+(-ComplexInterval(other))

    def __rsub__(self, other):
        return ComplexInterval(other)-self

    def __mul__(self, other):
        other = ComplexInterval(other)
        return ComplexInterval(self.re*other.re-self.im*other.im,
                               self.re*other.im+self.im*other.re)

    __rmul__ = __mul__

    def conjugate(self):
        return ComplexInterval(self.re, -self.im)

    def norm_squared(self):
        return self.re*self.re+self.im*self.im

    def __truediv__(self, other):
        other = ComplexInterval(other)
        product = self*other.conjugate()
        denominator = other.norm_squared()
        return ComplexInterval(product.re/denominator, product.im/denominator)

    def __rtruediv__(self, other):
        return ComplexInterval(other)/self

    def magnitude_midpoint(self):
        return abs(complex(self.re.midpoint(), self.im.midpoint()))

    def encode(self):
        return {"real": self.re.encode(), "imaginary": self.im.encode()}


C = ComplexInterval


def solve_interval(matrix, rhs):
    a = [[C(value) for value in row] for row in matrix]
    b = [C(value) for value in rhs]
    pivots = []
    n = len(b)
    for col in range(n):
        allowed = [r for r in range(col, n) if a[r][col].norm_squared().lo > 0]
        if not allowed:
            raise ValueError("interval Gaussian pivot not separated from zero")
        pivot_row = max(allowed, key=lambda r: a[r][col].magnitude_midpoint())
        a[col], a[pivot_row] = a[pivot_row], a[col]
        b[col], b[pivot_row] = b[pivot_row], b[col]
        pivots.append(a[col][col].norm_squared().encode())
        for row in range(col+1, n):
            multiplier = a[row][col]/a[col][col]
            for j in range(col+1, n):
                a[row][j] = a[row][j]-multiplier*a[col][j]
            b[row] = b[row]-multiplier*b[col]
            a[row][col] = C(0)
    solution = [C(0) for _ in range(n)]
    for row in reversed(range(n)):
        solution[row] = (b[row]-sum(
            (a[row][j]*solution[j] for j in range(row+1, n)), C(0)))/a[row][row]
    return solution, pivots


def high_derivative_intervals(table, family, degree):
    x, amplitude = F(family["equilibrium_margin"]), F(family["boundary_amplitude"])
    exponential = positive_exp_interval(4*x, degree)
    tangent = (exponential-1)/(exponential+1)
    half, scale = F(table["liquidity_half"]), F(table["state_scale"])
    t = amplitude*tangent/half
    cheb = [[I(1), I(0), I(0), I(0)], [t, I(1), I(0), I(0)]]
    for _ in range(2, len(table["chebyshev_coefficients"])):
        row = []
        for derivative in range(4):
            lower = 2*derivative*cheb[-1][derivative-1] if derivative else I(0)
            row.append(2*t*cheb[-1][derivative]+lower-cheb[-2][derivative])
        cheb.append(row)
    rows = [[F(v) for v in row] for row in table["chebyshev_coefficients"]]
    dc = [[sum((rows[k][j]*cheb[k][r] for k in range(len(rows))), I(0))/half**r
           for j in range(64)] for r in range(4)]
    liquidity = {
        1: amplitude*(1-tangent*tangent),
        2: -2*amplitude*tangent*(1-tangent*tangent),
        3: -2*amplitude*(1-tangent*tangent)*(1-3*tangent*tangent),
    }
    def polynomial_x_derivative(start, ell_order, x_order):
        coefficients_here = dc[ell_order][start:start+31]
        for _ in range(x_order):
            coefficients_here = [j*coefficients_here[j]/scale
                                 for j in range(1, len(coefficients_here))]
        return polyval(coefficients_here, I(x/scale))

    def times_x_squared(start, x_order, ell_order):
        prefactors = [x*x, 2*x, F(2)]
        return sum((comb(x_order, j)*prefactors[j]*polynomial_x_derivative(
            start, ell_order, x_order-j) for j in range(min(2, x_order)+1)), I(0))

    ar, rr = {}, {}
    for xo in range(4):
        for eo in range(4-xo):
            ar[xo, eo] = times_x_squared(2, xo, eo)
            value = times_x_squared(33, xo, eo)
            if xo == 0:
                value = value-dc[eo][1]*(1+x)+(1 if eo == 0 else 0)
            elif xo == 1:
                value = value-dc[eo][1]
            rr[xo, eo] = value

    def z_chain(source):
        d = {(0, 0): source[0, 0]}
        for xo in range(4):
            d[xo, 0] = source[xo, 0]
            if xo <= 2:
                d[xo, 1] = source[xo, 1]*liquidity[1]
            if xo <= 1:
                d[xo, 2] = source[xo, 2]*liquidity[1]**2+source[xo, 1]*liquidity[2]
            if xo == 0:
                d[0, 3] = (source[0, 3]*liquidity[1]**3
                           +3*source[0, 2]*liquidity[1]*liquidity[2]
                           +source[0, 1]*liquidity[3])
        return d

    ad, rd = z_chain(ar), z_chain(rr)
    beta = {
        1: dc[1][0]*liquidity[1],
        2: dc[2][0]*liquidity[1]**2+dc[1][0]*liquidity[2],
        3: (dc[3][0]*liquidity[1]**3
            +3*dc[2][0]*liquidity[1]*liquidity[2]+dc[1][0]*liquidity[3]),
    }
    k_a, k_aa = F(.25)/(1+ad[0, 0])**2, -F(.5)/(1+ad[0, 0])**3
    kd = {
        (1, 0): k_a*ad[1, 0], (0, 1): k_a*ad[0, 1],
        (2, 0): k_aa*ad[1, 0]**2+k_a*ad[2, 0],
        (1, 1): k_aa*ad[1, 0]*ad[0, 1]+k_a*ad[1, 1],
        (0, 2): k_aa*ad[0, 1]**2+k_a*ad[0, 2],
    }
    eta, g, epsilon = F(family["eta"]), F(1.62), F(.03)
    second_x = {
        (2, 0): -2*kd[1, 0]-g*rd[2, 0],
        (1, 1): -kd[0, 1]-g*rd[1, 1]-2*eta*beta[2],
        (0, 2): -g*rd[0, 2]+2*eta*beta[2],
    }
    third_x = {
        (3, 0): -3*kd[2, 0]-g*rd[3, 0],
        (2, 1): -2*kd[1, 1]-g*rd[2, 1],
        (1, 2): -kd[0, 2]-g*rd[1, 2]-2*eta*beta[3],
        (0, 3): -g*rd[0, 3]+3*eta*beta[3],
    }
    b = [[[I(0) for _ in range(4)] for _ in range(4)] for _ in range(4)]
    c = [[[[I(0) for _ in range(4)] for _ in range(4)] for _ in range(4)] for _ in range(4)]
    for indices in product((0, 2), repeat=2):
        key = (indices.count(0), indices.count(2))
        b[0][indices[0]][indices[1]] = second_x[key]
        b[1][indices[0]][indices[1]] = epsilon*g*rd[key]
    for indices in product((0, 2), repeat=3):
        key = (indices.count(0), indices.count(2))
        c[0][indices[0]][indices[1]][indices[2]] = third_x[key]
        c[1][indices[0]][indices[1]][indices[2]] = epsilon*g*rd[key]
    return b, c, {"beta_z": beta[1], "beta_zz": beta[2], "beta_zzz": beta[3]}


def bilinear(tensor, left, right, zero):
    return [sum((tensor[i][j][k]*left[j]*right[k] for j in range(4) for k in range(4)), zero())
            for i in range(4)]


def trilinear(tensor, left, middle, right, zero):
    return [sum((tensor[i][j][k][l]*left[j]*middle[k]*right[l]
                 for j in range(4) for k in range(4) for l in range(4)), zero())
            for i in range(4)]


def interval_coefficient(channels, family, root, b_tensor, c_tensor):
    eta, ratio, epsilon = F(family["eta"]), F(family["receiver_ratio"]), F(.03)
    scalar = coefficients(channels, eta, ratio, root)
    alpha = scalar["alpha"]
    omega = interval_sqrt(scalar["a3"]/scalar["a1"])
    s = C(0, omega)
    a, b, p, q = [scalar[key] for key in ("a", "b", "p", "q")]
    matrix = [[C(a), C(1), C(b+root*ratio/2), C(root*(1-ratio)/2)],
              [C(p), C(-epsilon), C(q), C(0)],
              [C(2*eta), C(0), C(-eta), C(0)],
              [C(0), C(0), C(alpha), C(-alpha)]]
    rz = 2*eta/(s+eta)
    right = [C(1), (C(p)+C(q)*rz)/(s+epsilon), rz, C(alpha)*rz/(s+alpha)]
    norm = interval_sqrt(sum((v.norm_squared() for v in right), I(0)))
    right = [v/norm for v in right]
    lw = C(root*(1-ratio)/2)/(s+alpha)
    lh = 1/(s+epsilon)
    lz = (C(b+root*ratio/2)+C(q)*lh+C(alpha)*lw)/(s+eta)
    left_row = [C(1), lh, lz, lw]
    overlap = sum((l*r for l, r in zip(left_row, right)), C(0))
    left_row = [v/overlap for v in left_row]
    right_bar = [v.conjugate() for v in right]
    b_complex = [[[C(value) for value in row] for row in plane] for plane in b_tensor]
    c_complex = [[[[C(value) for value in row] for row in plane] for plane in cube] for cube in c_tensor]
    b11 = bilinear(b_complex, right, right_bar, C)
    b20 = bilinear(b_complex, right, right, C)
    w11, pivots11 = solve_interval(matrix, b11)
    resonance = [[(2*s if i == j else C(0))-matrix[i][j] for j in range(4)] for i in range(4)]
    w20, pivots20 = solve_interval(resonance, b20)
    cubic = trilinear(c_complex, right, right, right_bar, C)
    mixed11 = bilinear(b_complex, right, w11, C)
    mixed20 = bilinear(b_complex, right_bar, w20, C)
    g21 = sum((left_row[i]*(cubic[i]-2*mixed11[i]+mixed20[i]) for i in range(4)), C(0))
    l1 = g21.re/(2*omega)
    return {"l1": l1, "omega": omega, "g21": g21,
            "right": right, "left_row": left_row, "overlap_before_normalization": overlap,
            "linear_pivots_norm_squared": pivots11,
            "resonance_pivots_norm_squared": pivots20}


def mp_fraction(value):
    value = F(value)
    return mp.mpf(value.numerator)/value.denominator


def mp_exact_fraction(value):
    sign, mantissa, exponent, _ = value._mpf_
    numerator = -mantissa if sign else mantissa
    return F(numerator * (1 << exponent)) if exponent >= 0 else F(numerator, 1 << (-exponent))


def mp_check(table, family, root, b_intervals, c_intervals, precision):
    mp.mp.dps = precision
    d, eta, ratio, amplitude = [mp_fraction(family[key]) for key in (
        "equilibrium_margin", "eta", "receiver_ratio", "boundary_amplitude")]
    epsilon, g = mp_fraction(.03), mp_fraction(1.62)
    half, scale = mp_fraction(table["liquidity_half"]), mp_fraction(table["state_scale"])
    rows = [[mp_fraction(value) for value in row] for row in table["chebyshev_coefficients"]]
    alpha = eta*ratio

    def nonlinearity(x, z):
        tangent = mp.tanh(z)
        coordinate = amplitude*tangent/half
        values, derivatives = [mp.mpf(1), coordinate], [mp.mpf(0), mp.mpf(1)]
        for _ in range(2, len(rows)):
            derivatives.append(2*values[-1]+2*coordinate*derivatives[-1]-derivatives[-2])
            values.append(2*coordinate*values[-1]-values[-2])
        coefficients_here = [sum(row[j]*values[k] for k, row in enumerate(rows)) for j in range(64)]
        boundary_ell = sum(row[0]*derivatives[k] for k, row in enumerate(rows))/half
        rho = coefficients_here[1]
        call = x*x*mp.polyval(list(reversed(coefficients_here[2:33])), x/scale)
        risk = 1-rho*(1+x)+x*x*mp.polyval(list(reversed(coefficients_here[33:64])), x/scale)
        restoring = 1+mp_fraction(.25)*call/(1+call)
        bz = boundary_ell*amplitude*(1-tangent*tangent)
        return [-restoring*(x-d)-g*risk-eta*bz*(2*x-z), epsilon*g*risk]

    derivatives = {}
    for output in (0, 1):
        for order in (1, 2, 3):
            for xo in range(order+1):
                zo = order-xo
                derivatives[output, xo, zo] = mp.diff(
                    lambda x, z: nonlinearity(x, z)[output], (d, 2*d), (xo, zo))
    a, b = derivatives[0, 1, 0], derivatives[0, 0, 1]
    p, q = derivatives[1, 1, 0], derivatives[1, 0, 1]
    c1 = epsilon+eta-a
    c2 = eta*epsilon-a*(epsilon+eta)-p-2*eta*b
    c3 = -eta*(a*epsilon+p+2*epsilon*b+2*q)

    def quartic(gain):
        return (c1+alpha, c2+alpha*(c1-gain),
                c3+alpha*(c2-gain*(epsilon+eta)), alpha*(c3-gain*epsilon*eta))

    def determinant3(gain):
        a1, a2, a3, a4 = quartic(gain)
        return a1*a2*a3-a3*a3-a1*a1*a4

    gain = mp.findroot(determinant3, (mp_fraction(root.lo), mp_fraction(root.hi)),
                       tol=mp.mpf(10)**(-precision+10))
    if not root.lo <= mp_exact_fraction(gain) <= root.hi:
        raise ValueError("high-precision critical point left the retained interval")
    a1, _, a3, _ = quartic(gain)
    omega = mp.sqrt(a3/a1)
    s = mp.j*omega
    matrix = mp.matrix([[a, 1, b+gain*ratio/2, gain*(1-ratio)/2],
                        [p, -epsilon, q, 0], [2*eta, 0, -eta, 0], [0, 0, alpha, -alpha]])
    rz = 2*eta/(s+eta)
    right = [mp.mpc(1), (p+q*rz)/(s+epsilon), rz, alpha*rz/(s+alpha)]
    norm = mp.sqrt(sum(abs(value)**2 for value in right))
    right = [value/norm for value in right]
    lh, lw = 1/(s+epsilon), gain*(1-ratio)/2/(s+alpha)
    left = [mp.mpc(1), lh, (b+gain*ratio/2+q*lh+alpha*lw)/(s+eta), lw]
    overlap = sum(l*r for l, r in zip(left, right))
    left = [value/overlap for value in left]
    b_tensor = [[[mp.mpf(0) for _ in range(4)] for _ in range(4)] for _ in range(4)]
    c_tensor = [[[[mp.mpf(0) for _ in range(4)] for _ in range(4)] for _ in range(4)] for _ in range(4)]
    all_enclosed = True
    for output in (0, 1):
        for indices in product((0, 2), repeat=2):
            value = derivatives[output, indices.count(0), indices.count(2)]
            b_tensor[output][indices[0]][indices[1]] = value
            box = b_intervals[output][indices[0]][indices[1]]
            all_enclosed = all_enclosed and box.lo <= mp_exact_fraction(value) <= box.hi
        for indices in product((0, 2), repeat=3):
            value = derivatives[output, indices.count(0), indices.count(2)]
            c_tensor[output][indices[0]][indices[1]][indices[2]] = value
            box = c_intervals[output][indices[0]][indices[1]][indices[2]]
            all_enclosed = all_enclosed and box.lo <= mp_exact_fraction(value) <= box.hi
    right_bar = [mp.conj(value) for value in right]
    b11 = bilinear(b_tensor, right, right_bar, mp.mpc)
    b20 = bilinear(b_tensor, right, right, mp.mpc)
    w11 = list(mp.lu_solve(matrix, mp.matrix(b11)))
    w20 = list(mp.lu_solve(2*s*mp.eye(4)-matrix, mp.matrix(b20)))
    cubic = trilinear(c_tensor, right, right, right_bar, mp.mpc)
    mixed11 = bilinear(b_tensor, right, w11, mp.mpc)
    mixed20 = bilinear(b_tensor, right_bar, w20, mp.mpc)
    g21 = sum(left[i]*(cubic[i]-2*mixed11[i]+mixed20[i]) for i in range(4))
    l1 = mp.re(g21)/(2*omega)
    residuals = [
        max(abs(sum(matrix[i, j]*right[j] for j in range(4))-s*right[i]) for i in range(4)),
        max(abs(sum(left[i]*matrix[i, j] for i in range(4))-s*left[j]) for j in range(4)),
        abs(sum(left[i]*right[i] for i in range(4))-1),
        abs(sum(abs(value)**2 for value in right)-1),
        abs(determinant3(gain)),
    ]
    result = {"precision_decimal_digits": precision,
              "critical_gain": mp.nstr(gain, precision), "frequency": mp.nstr(omega, precision),
              "l1": mp.nstr(l1, precision), "g21_real": mp.nstr(mp.re(g21), precision),
              "g21_imaginary": mp.nstr(mp.im(g21), precision),
              "max_normalization_eigenvector_residual": mp.nstr(max(residuals), precision),
              "all_numerical_derivatives_inside_rational_intervals": bool(all_enclosed),
              "right_vector": [[mp.nstr(mp.re(v), precision), mp.nstr(mp.im(v), precision)] for v in right],
              "left_hermitian_row": [[mp.nstr(mp.re(v), precision), mp.nstr(mp.im(v), precision)] for v in left]}
    return result, l1, max(residuals)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a new output path is required")
    started = time.perf_counter()
    protocol_path = HERE/"causal_hopf_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen source changed: "+name)
    I.bits = protocol["proof"]["fraction_bits"]
    family = protocol["family"]
    previous = json.loads((HERE/"causal_linearization_v1.json").read_text())
    original_protocol = previous["protocol"]
    candidates = [r for f in previous["gain_families"]
                  if f["eta"] == family["eta"] and f["receiver_ratio"] == family["receiver_ratio"]
                  for r in f["in_domain_candidates"]]
    if len(candidates) != 1 or not candidates[0]["proved"]:
        raise ValueError("the predeclared primary root is not uniquely identified")
    record = candidates[0]["root_interval"]
    root = I(F(record["lower_fraction"]), F(record["upper_fraction"]))
    table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
    channels = point_channels(table, original_protocol)
    b, c, extra = high_derivative_intervals(table, family, protocol["proof"]["exp_taylor_degree"])
    answer = interval_coefficient(channels, family, root, b, c)
    numeric, values, residuals = [], [], []
    for precision in protocol["independent_numeric_check"]["decimal_precisions"]:
        report, value, residual = mp_check(table, family, root, b, c, precision)
        numeric.append(report)
        values.append(value)
        residuals.append(residual)
    difference = abs(values[0]-values[1])
    checks = {
        "l1_rational_interval_excludes_zero": answer["l1"].sign() != 0,
        "all_high_precision_l1_inside_interval": all(answer["l1"].lo <= mp_exact_fraction(v) <= answer["l1"].hi for v in values),
        "all_high_precision_tensors_inside_rational_intervals": all(v["all_numerical_derivatives_inside_rational_intervals"] for v in numeric),
        "high_precision_difference": bool(difference <= protocol["budgets"]["high_precision_l1_absolute_difference"]),
        "normalization_and_eigenvector_residual": bool(max(residuals) <= protocol["budgets"]["normalization_and_eigenvector_residual"]),
    }
    nonzero_b = [{"output": i, "input": [j, k], "interval": b[i][j][k].encode()}
                for i, j, k in product(range(4), repeat=3) if b[i][j][k].lo != 0 or b[i][j][k].hi != 0]
    nonzero_c = [{"output": i, "input": [j, k, l], "interval": c[i][j][k][l].encode()}
                for i, j, k, l in product(range(4), repeat=4) if c[i][j][k][l].lo != 0 or c[i][j][k][l].hi != 0]
    result = {
        "schema": "hepta-hcsn-single-family-hopf-result-v1", "protocol": protocol,
        "protocol_sha256": sha(protocol_path), "probe_sha256": sha(Path(__file__)),
        "critical_gain_interval": root.encode(), "frequency_interval": answer["omega"].encode(),
        "l1_interval": answer["l1"].encode(), "g21_interval": answer["g21"].encode(),
        "normalized_right_interval": [v.encode() for v in answer["right"]],
        "normalized_left_hermitian_row_interval": [v.encode() for v in answer["left_row"]],
        "linear_solve_pivot_norm_squared_intervals": answer["linear_pivots_norm_squared"],
        "resonance_solve_pivot_norm_squared_intervals": answer["resonance_pivots_norm_squared"],
        "nonzero_second_derivative_intervals": nonzero_b,
        "nonzero_third_derivative_intervals": nonzero_c,
        "extra_derivative_intervals": {key: value.encode() for key, value in extra.items()},
        "independent_high_precision": numeric,
        "high_precision_l1_difference": mp.nstr(difference, 60),
        "checks": checks, "pass": bool(all(checks.values())),
        "criticality": "subcritical" if answer["l1"].sign() > 0 else "supercritical" if answer["l1"].sign() < 0 else "inconclusive",
        "elapsed_seconds": time.perf_counter()-started, "device": "CPU",
        "claim_boundary": protocol["claim_boundary"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(result, indent=2, allow_nan=False)+"\n"
    with args.output.open("x") as handle:
        handle.write(serialized)
    print(json.dumps({key: result[key] for key in ("pass", "criticality", "l1_interval",
                                                   "high_precision_l1_difference", "elapsed_seconds")}, indent=2))


if __name__ == "__main__":
    main()
