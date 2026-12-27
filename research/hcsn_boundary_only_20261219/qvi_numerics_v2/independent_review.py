"""Independent arithmetic audit of the enclosed boundary implementation.

No new physical qualification grid is generated. Rechecks all exposed 120
records, exact-rational basic interval operations, and deterministic contract
edge cases. mpmath comparisons are diagnostic checks, not the interval proof.
"""

from decimal import Decimal, localcontext, ROUND_UP
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import mpmath as mp

import enclosed_boundary as solver


def main():
    source = Path(solver.__file__)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    old = Path(sys.argv[1])
    output = Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=False)
    (output / "solver_before.py").write_bytes(source.read_bytes())
    (output / "review_before.py").write_bytes(Path(__file__).read_bytes())
    checks, edge_results = [], []
    started = time.perf_counter()

    def check(name, condition, **metadata):
        checks.append({"name": name, "passed": bool(condition), **metadata})

    intervals = [("-3", "-.5"), ("-1", "0"), ("0", "0"), (".1", "3"),
                 ("1e-40", "1e40"), ("-1e30", "-1e-30")]
    for precision in (24, 64):
        arithmetic = solver.Arithmetic(precision)
        for i, (al, ah) in enumerate(intervals):
            a = arithmetic.interval(Decimal(al), Decimal(ah))
            for j, (bl, bh) in enumerate(intervals):
                b = arithmetic.interval(Decimal(bl), Decimal(bh))
                left = (Fraction(a.low), Fraction(a.high))
                right = (Fraction(b.low), Fraction(b.high))
                operations = [("add", a + b, [x + y for x in left for y in right]),
                              ("mul", a * b, [x * y for x in left for y in right]),
                              ("sub", a - b, [x - y for x in left for y in right])]
                if not b.low <= 0 <= b.high:
                    operations.append(("div", a / b, [x / y for x in left for y in right]))
                else:
                    try:
                        a / b
                    except solver.PrecisionUnavailable:
                        check(f"division_rejected:{precision}:{i}:{j}", True)
                    else:
                        check(f"division_rejected:{precision}:{i}:{j}", False)
                for label, result, expected in operations:
                    check(f"exact_interval:{precision}:{i}:{j}:{label}",
                          Fraction(result.low) <= min(expected) <= max(expected) <= Fraction(result.high))
        for v in ("0", "1e-300", "2", "1e300"):
            original = Decimal(v)
            root = arithmetic.point(original).sqrt()
            check(f"sqrt_rational_square:{precision}:{v}", root.low >= 0 and
                  Fraction(root.low) ** 2 <= Fraction(original) <= Fraction(root.high) ** 2)
        cutoff = -4 * (precision + 20)
        for low, high in ((str(cutoff - 1), str(cutoff)), (str(cutoff), str(cutoff + 1)),
                          ("-10000", "-10000"), ("-1e-30", "0"), ("0", "3")):
            exponent = arithmetic.interval(Decimal(low), Decimal(high))
            result = exponent.exp()
            with mp.workdps(250):
                true_low, true_high = mp.exp(mp.mpf(low)), mp.exp(mp.mpf(high))
                passed = mp.mpf(str(result.low)) <= true_low <= true_high <= mp.mpf(str(result.high))
            check(f"exp_250_digit:{precision}:{low}:{high}", passed,
                  result=result.strings())
    rows = [json.loads(line) for line in (old / "points.jsonl").read_text().splitlines()]

    def exact_mp(value):
        n, d = float(value).as_integer_ratio()
        return mp.mpf(n) / d

    for row in rows:
        label = "exposed_record:" + str(row["index"])
        result, inputs = row["result"], row["input"]
        b_low, b_high = [Fraction(Decimal(x)) for x in result["boundary_interval"]]
        point = Fraction(result["boundary"])
        radius = Fraction(Decimal(result["absolute_error_upper"]))
        allowance = Fraction(1e-12) + Fraction(1e-13) * abs(point)
        allowance_lower = Fraction(Decimal(result["requested_error_lower"]))
        check(label + ":exact_output_error", max(abs(b_low - point), abs(b_high - point)) <= radius <= allowance_lower <= allowance)
        with mp.workdps(250):
            p = {key: exact_mp(value) for key, value in inputs["physics"].items()}
            mu, sig, rho, ref, H, a, K = (p[key] for key in solver.PARAMETERS)
            center = exact_mp(inputs["center"])
            lam = (mu + mp.sqrt(mu * mu + 2 * sig * sig * rho)) / (sig * sig)
            q, eps = mp.exp(-rho * ref), -mp.expm1(-rho * ref)
            delta = eps * (1 + lam * (H - center + mu / rho)) + lam * rho * K / a
            z_low, z_high = [mp.mpf(x) for x in result["root_interval"]]

            def residual(z):
                positive = max(z, mp.mpf(0))
                return eps * z + q * (positive + mp.expm1(-positive)) - delta

            lower_r, upper_r = residual(z_low), residual(z_high)
            check(label + ":root_residual_250_digit", lower_r <= 0 <= upper_r)
            for name, value in (("lambda_interval", lam), ("epsilon_interval", eps), ("delta_interval", delta)):
                low, high = [mp.mpf(x) for x in result[name]]
                check(label + ":geometry:" + name, low <= value <= high)
            derivative_low = eps / (eps + q * (-mp.expm1(-max(z_high, mp.mpf(0)))))
            derivative_high = eps / (eps + q * (-mp.expm1(-max(z_low, mp.mpf(0)))))
            reported_low, reported_high = [mp.mpf(x) for x in result["center_derivative_interval"]]
            check(label + ":derivative_over_root_bracket", reported_low <= derivative_low <= derivative_high <= reported_high)

    physical = {"drift": .1, "diffusion": .5, "discount": .8, "refractory": .4,
                "reset_level": 1., "reward_slope": 1.2, "event_cost": .15}
    reference = solver.boundary_map(physical, .2)
    with localcontext() as global_context:
        global_context.prec = 3
        global_context.rounding = ROUND_UP
        changed = solver.boundary_map(physical, .2)
    check("global_context_independence", reference["boundary_interval"] == changed["boundary_interval"]
          and reference["center_derivative_interval"] == changed["center_derivative_interval"])
    for label, physics, center, options in (
            ("zero_diffusion", {**physical, "diffusion": 0.}, .2, {}),
            ("nan_center", physical, float("nan"), {}),
            ("zero_absolute_tolerance", physical, .2, {"absolute_tolerance": 0.}),
            ("duplicate_precision", physical, .2, {"precisions": (64, 64)}),
            ("boolean_iterations", physical, .2, {"max_iterations": True}),
            ("unattainable_binary64_tolerance", physical, .2,
             {"absolute_tolerance": math.ulp(0.), "relative_tolerance": 0.,
              "precisions": (24, 48), "max_iterations": 64})):
        try:
            returned = solver.boundary_map(physics, center, **options)
        except solver.DomainError as error:
            edge_results.append({"case": label, "exception": type(error).__name__, "message": str(error)})
            check("contract_rejection:" + label, True)
        else:
            edge_results.append({"case": label, "unexpected_return": returned})
            check("contract_rejection:" + label, False)
    check("source_unchanged", source_hash == hashlib.sha256(source.read_bytes()).hexdigest())
    report = {"schema": "hcsn.qvi-boundary-independent-review.v1", "source_sha256": source_hash,
              "exposed_points_sha256": hashlib.sha256((old / "points.jsonl").read_bytes()).hexdigest(),
              "scope": "Independent arithmetic/algorithm review and deterministic contract tests; no fresh physical qualification grid",
              "mpmath_version": mp.__version__, "python": sys.version,
              "checks": checks, "edge_results": edge_results, "check_count": len(checks),
              "passed": all(x["passed"] for x in checks), "wall_seconds": time.perf_counter() - started}
    (output / "INDEPENDENT_REVIEW.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": report["check_count"],
                      "failed": [x["name"] for x in checks if not x["passed"]],
                      "wall_seconds": report["wall_seconds"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
