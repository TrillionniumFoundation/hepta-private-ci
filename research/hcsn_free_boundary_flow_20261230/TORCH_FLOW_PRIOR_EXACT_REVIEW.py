"""Exact rational comparison of saved values; no Torch/SciPy or model execution."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


RAW_SHA = "a0df3ee01f2817cc5908c4b0b4def5f8338d2d02d711fc91918726886ef45b27"
CASE = "random_d2_N16"


def packed(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def display(value):
    with localcontext() as context:
        context.prec = 80
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def distance_interval(vector, lower, upper):
    low = high = F(0)
    for observed, left, right in zip(map(F, vector), (lower, -upper), (upper, -lower)):
        low += max(left-observed, observed-right, F(0))
        high += max(abs(observed-left), abs(observed-right))
    return low, high


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=here/"TORCH_FIXED_FLOW_RESULTS.v1.json")
    parser.add_argument("--output", type=Path, default=here/"TORCH_FLOW_PRIOR_EXACT_REVIEW.json")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("exclusive new output required")
    raw = args.input.read_bytes()
    if hashlib.sha256(raw).hexdigest() != RAW_SHA:
        raise ValueError("saved qualification result identity mismatch")
    data = json.loads(raw)
    rows = [row for row in data["cases"] if row["name"] == CASE]
    if len(rows) != 1:
        raise ValueError("exactly one frozen case required")
    row = rows[0]
    duration, steps = F(data["protocol"]["duration"]), row["steps"]
    initial = tuple(map(F, row["input"]["s0"]))
    rates = [[list(map(F, r)) for r in row["input"][name]] for name in ("q0", "q1")]
    if (row["dimension"], steps, duration, initial) != (2, 16, F(3, 4), (F(1, 8), F(-1, 8))):
        raise ValueError("saved two-state input contract changed")
    if any(q[i][i] != 0 or q[i][1-i] < 0 for q in rates for i in range(2)):
        raise ValueError("saved rates are not zero-diagonal and nonnegative")
    endpoint_sums = [q[0][1]+q[1][0] for q in rates]
    weights = [F(2*k+1, 2*steps) for k in range(steps)]
    exponent = sum((duration/steps)*((1-w)*endpoint_sums[0]+w*endpoint_sums[1]) for w in weights)
    if not (0 < exponent < 1):
        raise ValueError("alternating-series monotonicity profile not satisfied")
    term = total = F(1)
    upper = None
    for degree in range(1, 50):
        term *= -exponent/degree
        total += term
        if degree == 48:
            upper = initial[0]*total
    lower = initial[0]*total
    values = row["directions"]["prior_only"]
    torch_error = distance_interval(values["BP_tangent"], lower, upper)
    scipy_error = distance_interval(values["Frechet_tangent"], lower, upper)
    tolerance = F(data["protocol"]["tangent_l1_tolerance"])
    checks = {
        "midpoint_exponent_equals_endpoint_integral": exponent == duration*sum(endpoint_sums)/2,
        "midpoint_exponent_equals_45_over_64": exponent == F(45, 64),
        "nonempty_positive_rational_bracket": 0 < lower < upper,
        "bracket_width_below_1e_minus_70": upper-lower < F(1, 10**70),
        "saved_torch_error_strictly_exceeds_frozen_tolerance": torch_error[0] > tolerance,
        "saved_scipy_error_below_2e_minus_16": scipy_error[1] < F(2, 10**16),
    }
    result = {
        "schema": "hepta.hcsn.torch-flow-prior-exact-review.v1",
        "raw_result_sha256": RAW_SHA,
        "review_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "frozen_source_sha256": data["source_sha256"],
        "case": CASE,
        "input_interpretation": "JSON floats round-trip to saved binary64; Fraction(float) is exact.",
        "identity": "(1,-1)Q=-(a+b)(1,-1); prior-only tangent=(1/8)*exp(-45/64)*(1,-1).",
        "series": "sum_{j=0}^{49}(-x)^j/j! <= exp(-x) <= sum_{j=0}^{48}(-x)^j/j!; 0<x<1.",
        "exponent": packed(exponent), "coefficient": packed(initial[0]),
        "exact_positive_tangent_bracket": [packed(lower), packed(upper)],
        "bracket_width": packed(upper-lower),
        "saved_torch_tangent_exact": [packed(F(x)) for x in values["BP_tangent"]],
        "saved_scipy_tangent_exact": [packed(F(x)) for x in values["Frechet_tangent"]],
        "saved_torch_L1_error_bracket": [packed(x) for x in torch_error],
        "saved_scipy_L1_error_bracket": [packed(x) for x in scipy_error],
        "display_only": {"positive_tangent": display(lower), "width": display(upper-lower),
                         "torch_L1_error": [display(x) for x in torch_error],
                         "scipy_L1_error": [display(x) for x in scipy_error]},
        "checks": checks, "all_claims_verified": all(checks.values()),
        "scope": "Exact rational comparison of saved values to one analytic prior-direction solution. No re-execution or identification of the library kernel cause.",
        "torch_calls": 0, "scipy_calls": 0, "qualification_runs": 0,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"all_claims_verified": result["all_claims_verified"], "checks": checks}))
    return int(not result["all_claims_verified"])


if __name__ == "__main__":
    raise SystemExit(main())
