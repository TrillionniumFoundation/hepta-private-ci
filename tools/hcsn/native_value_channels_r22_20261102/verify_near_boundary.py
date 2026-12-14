"""Check native outputs against an independent 60-digit full-equity ODE integral.

Requires mpmath; no R11 equity code or native Taylor recurrence is used by the
oracle. Example: python verify_near_boundary.py --binary /tmp/hcsn
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import subprocess
import time

import mpmath as mp

BASE = [.08, .02, .6, .27, 6.39, 61.68, .23, .01, 1.]
PROFILES = [BASE, [.079, .0195, .59, .265, 6.30, 61., .15, .002, .5],
            [.081, .0205, .61, .275, 6.48, 62.4, .4, .04, 2.]]


def oracle(values):
    r, delta, alpha, tax, coupon, principal, sigma, liquidity, maturity, x = values
    s2 = sigma * sigma
    a = (r - delta - s2 / 2) / s2
    z = mp.sqrt(a * a + 2 * r / s2)
    rate = r + liquidity
    zt = mp.sqrt(a * a + 2 * rate / s2)
    eta, gamma = z - a, z + a
    s = sigma * mp.sqrt(maturity)
    c, p = coupon / maturity, principal / maturity
    q, discount = p - c / rate, mp.exp(-rate * maturity)
    cost = (1 - tax) * coupon + (1 - discount) * q
    cdf = lambda u: mp.erfc(-u / mp.sqrt(2)) / 2

    def bfun(y):
        return (cdf(y * s) - mp.exp((z * z - y * y) * s * s / 2)
                * cdf(-z * s)) / (z + y)

    bs = bfun(-zt) + bfun(zt)
    boundary = (cost / eta + q * discount * (bfun(-a) + bfun(a)) + c / rate * bs)
    boundary /= delta / (eta - 1) + alpha / maturity * bs

    def hit(v):
        f = cdf(-v / s - a * s) + mp.exp(-2 * a * v) * cdf(-v / s + a * s)
        g = (mp.exp((-a + zt) * v) * cdf(-v / s - zt * s)
             + mp.exp((-a - zt) * v) * cdf(-v / s + zt * s))
        debt = c / rate + discount * q * (1 - f) + (alpha * boundary / maturity - c / rate) * g
        return f, g, debt

    def integrand(u):
        # Green solution of E''+2aE'-2rE/sigma^2=-2n/sigma^2 with E(0)=E'(0)=0.
        gap = x * (1 - u)
        flow = delta * boundary * mp.exp(x * u) - (1 - tax) * coupon + hit(x * u)[2] - p
        return mp.exp(-gamma * gap) * mp.expm1(2 * z * gap) * flow

    equity = -x / (z * s2) * mp.quad(integrand, [0, 1])
    f, g, debt = hit(x)
    return [boundary, equity, f, g, debt]


def native(binary, rows):
    result = []
    for start in range(0, len(rows), 128):
        payload = "".join(" ".join(format(v, ".17g") for v in row) + "\n" for row in rows[start:start + 128])
        process = subprocess.run([str(binary)], input=payload, text=True, capture_output=True, check=True)
        result.extend(json.loads(line) for line in process.stdout.splitlines())
    if len(result) != len(rows):
        raise AssertionError("native row count mismatch")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--box-grid", action="store_true", help="also check all 512 physical-box corners")
    parser.add_argument("--prior-binary", type=Path, help="verify bit-identical old-domain values and tangents")
    args = parser.parse_args()
    started = time.perf_counter()
    mp.mp.dps = 60
    distances = [0., 1e-12, 1e-10, 1e-8, 1e-6, .00025, .000999999, .001,
                 .001000001, .0015, .001999999, .002, .002000001,
                 .002499999, .0025, .002500001, .003, .00375,
                 .004999999, .005, .005000001, .1, .6]
    rows = [BASE + [x] for x in distances]
    rows += [profile + [x] for profile in PROFILES[1:] for x in [0., 1e-8, .0009, .0015, .0021, .02, .6]]
    corners = [list(values) for values in itertools.product(*zip(PROFILES[1], PROFILES[2]))]
    if args.box_grid:
        rows += [profile + [x] for profile in corners for x in [.0025, .00375, .005]]
    observed = native(args.binary, rows)
    reference = []
    for index, row in enumerate(rows):
        reference.append(oracle([mp.mpf(v) for v in row]))
        if args.box_grid and (index + 1) % 256 == 0:
            print(f"independent value oracles: {index + 1}/{len(rows)}", flush=True)
    max_abs = [0.] * 5
    max_near_relative = 0.
    for row, actual, expected in zip(rows, observed, reference):
        for output, (value, truth) in enumerate(zip(actual["values"], expected)):
            error = float(abs(mp.mpf(value) - truth))
            max_abs[output] = max(max_abs[output], error)
            tolerance = 2e-12 if output in (2, 3) else 2e-10
            if not math.isfinite(value) or error > tolerance:
                raise AssertionError(f"value mismatch output={output}, x={row[-1]}, error={error}")
        if 0 < row[-1] <= .001:
            relative = float(abs(mp.mpf(actual["values"][1]) / expected[1] - 1))
            max_near_relative = max(max_near_relative, relative)
            if relative > 5e-10:
                raise AssertionError(f"near-boundary relative equity error {relative}")
        if row[-1] == 0:
            if actual["values"][1] != 0. or any(actual["jacobian"][1]):
                raise AssertionError("equity matching/pasting or parameter tangents failed at x=0")
            if any(actual["jacobian"][index][9] >= 0 for index in (2, 3)):
                raise AssertionError("expected negative continuation-side risk derivative")

    derivative_rows = [BASE + [x] for x in [0., 1e-8, .001, .0015, .002, .0025, .003, .00375, .005, .05]]
    derivative_rows += [profile + [.0015] for profile in PROFILES[1:]]
    if args.box_grid:
        derivative_rows += [corners[index] + [.00375] for index in list(range(0, 512, 17)) + [511]]
    derivative_observed = native(args.binary, derivative_rows)
    step = mp.mpf("1e-25")
    max_scaled_gradient = 0.
    for row_index, (row, actual) in enumerate(zip(derivative_rows, derivative_observed)):
        for coordinate in range(10):
            perturbed = [mp.mpf(v) for v in row]
            perturbed[coordinate] += mp.j * step
            derivatives = [mp.im(v) / step for v in oracle(perturbed)]
            for output, truth in enumerate(derivatives):
                value = actual["jacobian"][output][coordinate]
                error = float(abs(value - truth) / (1 + abs(truth)))
                max_scaled_gradient = max(max_scaled_gradient, error)
                if not math.isfinite(value) or error > 2e-8:
                    raise AssertionError(f"Jacobian mismatch output={output}, coordinate={coordinate}, x={row[-1]}, error={error}")
        if args.box_grid and (row_index + 1) % 8 == 0:
            print(f"independent Jacobian rows: {row_index + 1}/{len(derivative_rows)}", flush=True)

    # ODE residual from a centered difference of the native state tangent.
    centers, h = [.0005, .00125, .00175, .00249, .00251, .003, .00375, .00499, .00501, .03, .3], 1e-6
    stencil = native(args.binary, [BASE + [x + offset] for x in centers for offset in [-h, 0, h]])
    max_scaled_residual = 0.
    for index, x in enumerate(centers):
        left, middle, right = stencil[3 * index:3 * index + 3]
        boundary, equity, _, _, debt = middle["values"]
        ex = middle["jacobian"][1][9]
        exx = (right["jacobian"][1][9] - left["jacobian"][1][9]) / (2 * h)
        r, delta, alpha, tax, coupon, principal, sigma, liquidity, maturity = BASE
        flow = delta * boundary * math.exp(x) - (1 - tax) * coupon + debt - principal / maturity
        residual = .5 * sigma * sigma * exx + (r - delta - .5 * sigma * sigma) * ex - r * equity + flow
        scaled = abs(residual) / (1 + abs(flow))
        max_scaled_residual = max(max_scaled_residual, scaled)
        if scaled > 2e-6:
            raise AssertionError(f"independent ODE residual at x={x}: {scaled}")

    negative = subprocess.run([str(args.binary)], input=" ".join(map(str, BASE + [-1e-12])) + "\n",
                              text=True, capture_output=True)
    if negative.returncode == 0 or negative.stdout:
        raise AssertionError("negative log-distance must remain outside the profile")
    prior_rows = [row for row in rows if row[-1] >= .005]
    if args.prior_binary and native(args.binary, prior_rows) != native(args.prior_binary, prior_rows):
        raise AssertionError("the previously admitted domain changed values or tangents")
    report = {"status": "pass", "oracle": "mpmath 60-digit Green integral of full equity ODE",
              "value_rows": len(rows), "jacobian_rows": len(derivative_rows), "jacobian_entries": len(derivative_rows) * 50,
              "max_abs_errors_boundary_equity_F_G_debt": max_abs,
              "max_near_equity_relative_error": max_near_relative,
              "max_scaled_jacobian_error": max_scaled_gradient,
              "max_scaled_native_ODE_residual": max_scaled_residual,
              "boundary_convention": "x=0 risk tangents are right derivatives; x<0 rejected",
              "binary_sha256": hashlib.sha256(args.binary.read_bytes()).hexdigest(),
              "physical_box_corner_count": len(corners) if args.box_grid else 0,
              "prior_binary_sha256": hashlib.sha256(args.prior_binary.read_bytes()).hexdigest() if args.prior_binary else None,
              "bit_identical_prior_domain_rows": len(prior_rows) if args.prior_binary else None,
              "wall_seconds": time.perf_counter() - started,
              "limits": "bounded Linux FP64 profile; no full-domain error proof, negative-region smoothing, network or HIA claim"}
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
