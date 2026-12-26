"""Whole-i64 Core ranges and uniform real-input Q24 approximation bounds.

This statically interprets the frozen straight-line Core with integer interval
bounds. It does not execute or independently prove the machine-code backend.
The uniform approximation argument is in Q24_UNIFORM_ERROR_ZH.md.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
Q = 1 << 24
I64 = (-(1 << 63), (1 << 63)-1)
EXPECTED = {
    "hia/restoring_q24.core.json": "d7cc7266a5cabd8e564fa2a2d060c10607cdb3df5f3258cbc1345ee133cadc06",
    "confinement.py": "611ec6ee3006b4909648e70a3181f2c776b596504a5f223b844f82e76d47df3a"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def refined_branch(value_name, predicate, truth, ranges):
    lo, hi = ranges[value_name]
    operator, lhs, rhs = predicate
    if value_name != lhs:
        return lo, hi
    threshold_low, threshold_high = ranges[rhs]
    if threshold_low != threshold_high:
        raise ValueError("only frozen scalar-threshold predicates are admitted")
    threshold = threshold_low
    if operator == "compare.lt":
        hi = min(hi, threshold-1) if truth else hi
        lo = lo if truth else max(lo, threshold)
    elif operator == "compare.gt":
        lo = max(lo, threshold+1) if truth else lo
        hi = hi if truth else min(hi, threshold)
    else:
        raise ValueError("unsupported predicate")
    return None if lo > hi else (lo, hi)


def core_ranges(program):
    function, = program["functions"]
    block, = function["blocks"]
    if (function["name"] != "restoring_q24" or function["returns"] != ["i64"]
            or block["term"] != {"op": "ret", "values": ["force"]}):
        raise ValueError("frozen single-function straight-line shape required")
    ranges, predicates, rows, arithmetic_maximum = {"x": I64}, {}, [], 0
    for operation in block["ops"]:
        output, = operation["out"]
        name, kind, arguments = output["name"], operation["op"], operation["args"]
        if kind == "const":
            value = operation["attrs"]["value"]
            interval = (value, value)
        elif kind in ("compare.lt", "compare.gt"):
            predicates[name] = (kind, *arguments)
            rows.append({"name": name, "op": kind, "role": "exact signed comparison"})
            continue
        elif kind == "select":
            condition, true_name, false_name = arguments
            possibilities = [refined_branch(true_name, predicates[condition], True, ranges),
                             refined_branch(false_name, predicates[condition], False, ranges)]
            possibilities = [value for value in possibilities if value is not None]
            interval = (min(value[0] for value in possibilities), max(value[1] for value in possibilities))
        else:
            a, b = (ranges[item] for item in arguments)
            if kind == "int.sub.checked":
                interval = (a[0]-b[1], a[1]-b[0])
            elif kind == "int.mul.checked":
                values = [x*y for x in a for y in b]
                interval = (min(values), max(values))
            elif kind == "int.div.checked":
                if not (a[0] >= 0 and b[0] == b[1] and b[0] > 0):
                    raise ValueError("division must have nonnegative numerator and fixed positive divisor")
                interval = (a[0]//b[0], a[1]//b[0])
            else:
                raise ValueError("unexpected Core operation: "+kind)
            arithmetic_maximum = max(arithmetic_maximum, abs(interval[0]), abs(interval[1]))
        if not I64[0] <= interval[0] <= interval[1] <= I64[1]:
            raise ArithmeticError("a full-range arithmetic bound exceeds i64: "+name)
        ranges[name] = interval
        rows.append({"name": name, "op": kind, "integer_range": list(interval)})
    return ranges, rows, arithmetic_maximum


def derive():
    identities = {name: sha(ROOT/name) for name in EXPECTED}
    if identities != EXPECTED:
        raise ValueError("frozen source identity mismatch")
    program = json.loads((HERE/"restoring_q24.core.json").read_text())
    ranges, rows, maximum = core_ranges(program)
    nominal = {"low": F(-1.), "core_low": F(-.12), "core_high": F(.2), "high": F(.3)}
    # Preserve the already-rounded width calculation of confinement.py.
    width_left = F(float(nominal["core_low"]-nominal["low"]))
    width_right = F(float(nominal["high"]-nominal["core_high"]))
    effective = {"low": nominal["core_low"]-width_left, "core_low": nominal["core_low"],
                 "core_high": nominal["core_high"], "high": nominal["core_high"]+width_right}
    fixed = {name: ranges[name][0] for name in nominal}
    decoded = {name: F(value, Q) for name, value in fixed.items()}
    input_error = F(1, 2*Q)
    side_rows = []
    for side, first, last in (("left", "low", "core_low"), ("right", "core_high", "high")):
        width = effective[last]-effective[first]
        quantized_width = decoded[last]-decoded[first]
        endpoint_error = max(abs(decoded[name]-effective[name]) for name in (first, last))
        minimum_width = min(width, quantized_width)
        force_error = F(18, Q)+6*(input_error+endpoint_error)/minimum_width
        decoded_error = F(18, Q)+6*endpoint_error/minimum_width
        side_rows.append({"side": side, "width": record(width),
            "quantized_width": record(quantized_width), "endpoint_error": record(endpoint_error),
            "uniform_force_error_with_input_quantization": record(force_error),
            "uniform_force_error_at_decoded_input": record(decoded_error)})
    error = max(F(int(row["uniform_force_error_with_input_quantization"]["numerator"]),
                  int(row["uniform_force_error_with_input_quantization"]["denominator"])) for row in side_rows)
    decoded_error = max(F(int(row["uniform_force_error_at_decoded_input"]["numerator"]),
                          int(row["uniform_force_error_at_decoded_input"]["denominator"])) for row in side_rows)
    separation = min(effective["core_high"], decoded["core_high"]-input_error)-max(
        effective["core_low"], decoded["core_low"]+input_error)
    checks = {"forty_nine_frozen_operations": len(rows) == 49,
              "original_endpoints_equal_effective_saturation_endpoints": effective == nominal,
              "nearest_even_frozen_constants": fixed == {name: round(value*Q) for name, value in nominal.items()},
              "all_integer_arithmetic_fits_i64": maximum <= (1 << 48),
              "output_range_within_four": ranges["force"] == (-4*Q, 4*Q),
              "active_side_unions_disjoint": separation > 0,
              "whole_input_error_below_original_five_e_minus_six_gate": error < F(1, 200000),
              "decoded_input_error_smaller": decoded_error < error}
    return {"schema": "hcsn-q24-whole-range-arithmetic-and-error-proof-v1",
            "pass": all(checks.values()), "checks": checks, "source_sha256": identities,
            "proof_source_sha256": sha(__file__), "scale": Q,
            "input_domain": "All real x for which nearest/ties-even Q*x is a legal i64; every legal i64 at decoded input also covered.",
            "real_reference": "Exact real smoothstep function with the frozen binary64 constants and pre-rounded widths, not literal IEEE evaluation of the Python oracle.",
            "integer_operation_bounds": rows, "maximum_absolute_arithmetic_bound": maximum,
            "ramp_bounds": side_rows, "active_side_separation": record(separation),
            "uniform_real_input_absolute_error": record(error),
            "uniform_decoded_input_absolute_error": record(decoded_error),
            "whole_mathematical_core_exact_zero": True,
            "new_native_executions": 0, "compiler_machine_refinement_proven": False,
            "derivative_approximation_proven": False,
            "scope": "Static signed-Core arithmetic proof and real function value approximation. Existing two native sample runs remain separate evidence; no complete neural kernel or training speed result."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = derive()
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("pass", "checks", "uniform_real_input_absolute_error",
                                                  "uniform_decoded_input_absolute_error")}, indent=2))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
