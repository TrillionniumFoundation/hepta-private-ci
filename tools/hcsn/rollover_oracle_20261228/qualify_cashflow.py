"""Independent 120/180-digit qualification of the version-2 cash-flow oracle."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time

import mpmath as mp
import numpy as np
import scipy

import oracle as frozen_v1
from cashflow_oracle import OutsideProfile, Parameters, UnresolvedNumerics, boundary


FROZEN_SHA256 = {
    "oracle.py": "6aea651e087c1ed5b0717f42615ff2885f48a55bdfec633901ebeb599506668f",
    "qualify.py": "7a81396e06f2a6599e6f4105936cf0a26d3ee08cee44e28ccdc6d52dd7f1852a",
}


def high_precision_boundary(row, digits):
    """Direct original Eq. (12); no version-2 survival/lifetime quadrature."""
    with mp.workdps(digits):
        r, delta, sigma, alpha, tax, liquidity, m, coupon, principal = [mp.mpf(float(x)) for x in row]
        s2, rate = sigma * sigma, r + liquidity
        a = (r - delta - s2 / 2) / s2
        z, zq = mp.sqrt(a*a + 2*r/s2), mp.sqrt(a*a + 2*rate/s2)
        eta, s = z - a, sigma * mp.sqrt(m)
        phi = lambda x: mp.exp(-x*x/2) / mp.sqrt(2*mp.pi)
        normal = lambda x: mp.erfc(-x/mp.sqrt(2))/2

        def big_b(y):
            if z + y == 0:
                return s * phi(z*s) - z*s*s*normal(-z*s)
            return (normal(y*s) - mp.exp((z*z-y*y)*s*s/2)*normal(-z*s)) / (z+y)

        c, p = coupon/m, principal/m
        gap, discount = p-c/rate, mp.exp(-rate*m)
        cost = (1-tax)*coupon - mp.expm1(-rate*m)*gap
        bs = big_b(-zq) + big_b(zq)
        value = (cost/eta + discount*gap*(big_b(-a)+big_b(a)) + c/rate*bs)
        value /= delta/(eta-1) + alpha/m*bs
        flow = (delta+alpha/m)*value - (1-tax)*coupon - p
        return value, flow


def zero_rate_limit(row, digits):
    """Independent q=0 limit from an integrated normal-CDF identity."""
    with mp.workdps(digits):
        _, delta, sigma, alpha, tax, _, m, coupon, principal = [mp.mpf(float(x)) for x in row]
        diffusion = sigma*sigma/2
        mu, eta = -delta-diffusion, (delta+diffusion)/diffusion
        normal = lambda x: mp.erfc(-x/mp.sqrt(2))/2
        phi = lambda x: mp.exp(-x*x/2) / mp.sqrt(2*mp.pi)

        def hit_integral(t):
            if t == 0:
                return mp.mpf(0)
            width = sigma*mp.sqrt(t)
            u = -mu*t/width
            return (2*normal(u)-1)/eta + mu*t*normal(-u) + width*phi(u)

        i_f = hit_integral(m)
        i_l = m/eta - mp.quad(hit_integral, [0, m])
        return ((1-tax)*coupon/eta + principal/m*i_f - coupon/m*i_l) / (diffusion+alpha/m*i_f)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=400)
    parser.add_argument("--seed", type=int, default=28122026)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("RESULTS.cashflow_v2.local.json"))
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("positive sample count required")
    started = time.perf_counter()
    here = Path(__file__).resolve().parent
    frozen = {name: hashlib.sha256((here/name).read_bytes()).hexdigest() for name in FROZEN_SHA256}
    if frozen != FROZEN_SHA256:
        raise AssertionError("frozen version-1 sources changed")
    kernel_path = here.parent / "calibrated_operator_r11_20261031/numerics/kernel.py"
    spec = importlib.util.spec_from_file_location("r11_cashflow_reference", kernel_path)
    kernel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kernel)
    rng = np.random.default_rng(args.seed)
    rows = [("legacy_domain", kernel.BASE.copy())]
    for _ in range(args.samples):
        row = kernel.LOWER + rng.random(9)*(kernel.UPPER-kernel.LOWER)
        for coordinate in (2, 5, 6):
            row[coordinate] = math.exp(math.log(kernel.LOWER[coordinate])
                + rng.random()*math.log(kernel.UPPER[coordinate]/kernel.LOWER[coordinate]))
        rows.append(("legacy_domain", row))
    for rate in (1e-4, 1e-8, 1e-12, 1e-16):
        row = kernel.BASE.copy()
        row[0], row[5] = rate, 0.
        rows.append(("low_rate_baseline", row))
    for sigma in (.08, .8):
        for maturity in (.01, 20.):
            for delta in (.01, .2):
                row = kernel.BASE.copy()
                row[0], row[1], row[2], row[5], row[6] = 1e-16, delta, sigma, 0., maturity
                rows.append(("low_rate_edge", row))
    accepted = {}
    rejections, failures, low_rates = [], [], []
    max_error, max_ref_disagreement, max_error_ratio, worst = 0., 0., 0., None
    mp.mp.dps = 180
    for index, (group, row) in enumerate(rows):
        reference120, _ = high_precision_boundary(row, 120)
        reference, ref_flow = high_precision_boundary(row, 180)
        ref_error = float(abs(reference-reference120)/max(1, abs(reference)))
        max_ref_disagreement = max(max_ref_disagreement, ref_error)
        if ref_error > 1e-60:
            raise AssertionError(f"high-precision reference did not stabilize at {index}: {ref_error}; {row.tolist()}")
        try:
            observed = boundary(Parameters(*row))
        except (ValueError, UnresolvedNumerics) as exc:
            record = {"index": index, "group": group, "parameters": row.tolist(),
                      "error_type": type(exc).__name__, "reason": str(exc),
                      "reference_boundary": float(reference), "reference_flow": float(ref_flow)}
            if reference <= 0 or ref_flow >= 0:
                rejections.append(record)
            else:
                failures.append(record)
            continue
        if reference <= 0 or ref_flow >= 0:
            failures.append({"index": index, "reason": "inadmissible reference accepted"})
            continue
        accepted[group] = accepted.get(group, 0) + 1
        absolute_error = float(abs(mp.mpf(observed["boundary"])-reference))
        scaled_error = absolute_error/max(1., abs(float(reference)))
        ratio = absolute_error/observed["estimated_abs_error"]
        max_error_ratio = max(max_error_ratio, ratio)
        if scaled_error >= max_error:
            max_error = scaled_error
            worst = {"index": index, "group": group, "parameters": row.tolist(),
                     "reference": mp.nstr(reference, 45), "observed": observed}
        if absolute_error > observed["requested_error_budget"] or ratio > 1:
            failures.append({"index": index, "reason": "observed error exceeds admission estimate", "ratio": ratio})
        if group == "low_rate_baseline":
            old = frozen_v1.boundary(Parameters(*row))
            low_rates.append({"q": float(row[0]), "reference_180_digits": mp.nstr(reference, 55),
                              "observed": observed, "absolute_error": absolute_error,
                              "historical_v1": old})
    controls = {}
    try:
        boundary(Parameters(*kernel.BASE), atol=1e-30, rtol=0.)
        controls["unresolved_tight_tolerance_rejected"] = False
    except UnresolvedNumerics:
        controls["unresolved_tight_tolerance_rejected"] = True
    row = kernel.BASE.copy()
    row[0], row[5] = 1e-20, 0.
    try:
        boundary(Parameters(*row))
        controls["outside_declared_rate_profile_rejected"] = False
    except OutsideProfile:
        controls["outside_declared_rate_profile_rejected"] = True
    for label, coordinate in (("zero_rate_rejected", 0), ("zero_payout_rejected", 1)):
        row = kernel.BASE.copy()
        row[coordinate] = 0.
        try:
            boundary(Parameters(*row))
            controls[label] = False
        except ValueError:
            controls[label] = True
    limit120, limit180 = zero_rate_limit(kernel.BASE, 120), zero_rate_limit(kernel.BASE, 180)
    checks = {"no_unexpected_numerical_rejections": not failures,
              "all_low_rate_baselines_admitted": len(low_rates) == 4,
              "all_low_rate_edges_admitted": accepted.get("low_rate_edge", 0) == 8,
              "sampled_error_within_estimate": max_error_ratio <= 1,
              "zero_rate_reference_converged": abs(limit120-limit180) < mp.mpf("1e-60"),
              **controls}
    checks = {name: bool(value) for name, value in checks.items()}
    report = {"schema": "hcsn.cashflow_oracle_qualification.v2", "seed": args.seed,
              "sources_sha256": {name: hashlib.sha256((here/name).read_bytes()).hexdigest()
                                 for name in ("cashflow_oracle.py", "qualify_cashflow.py")},
              "frozen_v1_sha256": frozen,
              "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                          "scipy": scipy.__version__, "mpmath": mp.__version__, "platform": platform.platform()},
              "sampled_profiles": len(rows), "accepted_by_group": accepted,
              "expected_local_admissibility_rejections": rejections,
              "unexpected_failures": failures, "low_rate_baselines": low_rates,
              "max_scaled_boundary_error": max_error, "max_actual_to_estimated_error_ratio": max_error_ratio,
              "max_120_to_180_digit_disagreement": max_ref_disagreement,
              "zero_rate_limit_180_digits": mp.nstr(limit180, 65), "worst_case": worst,
              "checks": checks, "passed": all(checks.values()),
              "elapsed_seconds": time.perf_counter()-started,
              "scope": "Local CPU v2 qualification; frozen v1 Colab results and R11 public API are unchanged. Estimates are not interval proofs."}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: report[key] for key in ("sampled_profiles", "accepted_by_group", "unexpected_failures",
                     "max_scaled_boundary_error", "max_actual_to_estimated_error_ratio", "checks", "passed", "elapsed_seconds")}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
