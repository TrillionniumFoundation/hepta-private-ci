"""Finite independent lattice oracle for the frozen outward u64 bridge."""
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import traceback


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "partition_quantization.py"
SOURCE_SHA256 = "83b762fca413a05e38c3189534c029f53acc2659f3e2ee2305e6c8b5226e907f"
MAXIMUM = (1 << 64) - 1


def require(condition, explanation):
    if not condition:
        raise RuntimeError(explanation)


def load_bridge():
    require(hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA256,
            "bridge identity differs before import")
    spec = importlib.util.spec_from_file_location("frozen_partition_bridge", SOURCE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def finite_lattice(bridge, report):
    units = (Fraction(1, 3), Fraction(1, 7), Fraction(2, 5))
    rows = []
    report["lattice"] = {"units": list(map(str, units)),
        "columns": ["unit_index", "upper_numerator_over_11", "lower_numerator_over_11",
                    "upward_integer", "downward_integer", "stop_recognized"],
        "rows": rows}
    separated_but_unrecognized = 0
    recognized = 0
    for unit_index, unit in enumerate(units):
        for i in range(1, 33):
            for j in range(33):
                upper, lower = Fraction(i, 11), Fraction(j, 11)
                # The reference enumerates lattice points, without integer division,
                # floor, ceil, or the implementation's quotient expression.
                points = [(k, k * unit) for k in range(25)]
                up = next(k for k, point in points if point >= upper)
                down = max(k for k, point in points if point <= lower)
                actual = bridge.quantize_bounds(upper, lower, unit)
                require((actual.stop_upper, actual.continuation_lower) == (up, down),
                        "explicit lattice enumeration disagrees")
                require(upper <= up * unit and down * unit <= lower,
                        "outward direction was lost")
                decision = up <= down
                require(not decision or upper <= lower, "false represented STOP dominance")
                require(lower - upper < unit or decision, "sharp separation condition failed")
                if upper <= lower and not decision:
                    separated_but_unrecognized += 1
                    require(lower - upper < unit, "unrecognized gap is at least one unit")
                recognized += int(decision)
                rows.append([unit_index, i, j, up, down, decision])
    require(len(rows) == 3168, "finite cohort changed")
    report["lattice"].update(cases=len(rows), recognized=recognized,
                            separated_but_unrecognized=separated_but_unrecognized)


def boundaries(bridge, report):
    smallest = math.ulp(0.0)
    large_unit = Fraction(1 << 1023)
    require(smallest / float(large_unit) == 0.0, "underflow contrast changed")
    cases = [
        ("u64_exact_endpoint", MAXIMUM, MAXIMUM, Fraction(1), MAXIMUM, MAXIMUM),
        ("lower_above_M_still_representable", MAXIMUM, Fraction(2 * MAXIMUM + 1, 2),
         Fraction(1), MAXIMUM, MAXIMUM),
        ("smallest_binary64_large_unit", smallest, Fraction(1, 4), large_unit, 1, 0),
        ("negative_zero_lower", 1, -0.0, Fraction(1), 1, 0),
        ("represented_2pow53_plus_one", float((1 << 53) + 1), 1 << 53,
         Fraction(1), 1 << 53, 1 << 53),
        ("represented_2pow63_plus_one", float((1 << 63) + 1), 1 << 63,
         Fraction(1), 1 << 63, 1 << 63),
        ("last_binary64_below_2pow64", math.nextafter(float(1 << 64), 0.0), 0,
         Fraction(1), (1 << 64) - 2048, 0),
        ("fractional_common_unit", 1.5, 2.5, Fraction(1, 2), 3, 5),
        ("largest_declared_ratio", Fraction((1 << 4096) - 1), 0,
         Fraction((1 << 4096) - 1), 1, 0),
        ("smallest_declared_ratio", Fraction(1, (1 << 4096) - 1), 0,
         Fraction(1, (1 << 4096) - 1), 1, 0),
    ]
    report["boundaries"] = []
    for name, upper, lower, unit, expected_up, expected_down in cases:
        actual = bridge.quantize_bounds(upper, lower, unit)
        require((actual.stop_upper, actual.continuation_lower) == (expected_up, expected_down),
                "boundary mismatch: " + name)
        if type(upper) is float:
            require(actual.source_stop_upper == Fraction.from_float(upper),
                    "binary64 represented value was changed")
        encoded = json.dumps(actual.record(), allow_nan=False)
        decoded = json.loads(encoded)
        require(int(decoded["stop_upper_u64_decimal"]) == expected_up and
                int(decoded["continuation_lower_u64_decimal"]) == expected_down,
                "decimal-string transport lost an integer")
        report["boundaries"].append({"name": name, "record": decoded})
    report["sharpness"] = []
    for n in (3, 17, 1009):
        actual = bridge.quantize_bounds(Fraction(1, n), Fraction(n - 1, n), Fraction(1))
        require((actual.stop_upper, actual.continuation_lower) == (1, 0),
                "sharpness witness changed")
        report["sharpness"].append({"n": n, "gap": str(Fraction(n - 2, n)),
                                     "unit": "1", "stop_recognized": False})


def rejection_and_abi(bridge, report):
    valid = bridge.quantize_bounds(Fraction(1, 2), Fraction(3, 2), Fraction(1, 4))
    cases = [
        ("bool_upper", TypeError, lambda: bridge.quantize_bounds(True, 0, Fraction(1))),
        ("bool_lower", TypeError, lambda: bridge.quantize_bounds(1, False, Fraction(1))),
        ("nan_upper", ValueError, lambda: bridge.quantize_bounds(float("nan"), 0, Fraction(1))),
        ("infinite_lower", ValueError, lambda: bridge.quantize_bounds(1, float("inf"), Fraction(1))),
        ("zero_upper", ValueError, lambda: bridge.quantize_bounds(0, 0, Fraction(1))),
        ("negative_zero_upper", ValueError, lambda: bridge.quantize_bounds(-0.0, 0, Fraction(1))),
        ("negative_lower", ValueError, lambda: bridge.quantize_bounds(1, -1, Fraction(1))),
        ("integer_unit", TypeError, lambda: bridge.quantize_bounds(1, 1, 1)),
        ("float_unit", TypeError, lambda: bridge.quantize_bounds(1, 1, 1.0)),
        ("zero_unit", ValueError, lambda: bridge.quantize_bounds(1, 1, Fraction(0))),
        ("negative_unit", ValueError, lambda: bridge.quantize_bounds(1, 1, Fraction(-1))),
        ("4097bit_numerator", ValueError, lambda: bridge.quantize_bounds(1 << 4096, 0, Fraction(1))),
        ("4097bit_denominator", ValueError, lambda: bridge.quantize_bounds(Fraction(1, 1 << 4096), 0, Fraction(1))),
        ("upper_above_u64", OverflowError, lambda: bridge.quantize_bounds(Fraction(2 * MAXIMUM + 1, 2), 0, Fraction(1))),
        ("lower_at_2pow64", OverflowError, lambda: bridge.quantize_bounds(1, MAXIMUM + 1, Fraction(1))),
        ("float_upper_at_2pow64", OverflowError, lambda: bridge.quantize_bounds(float(1 << 64), 0, Fraction(1))),
        ("float_lower_at_2pow64", OverflowError, lambda: bridge.quantize_bounds(1, float(1 << 64), Fraction(1))),
        ("implicit_valid_integer", TypeError, lambda: valid.arguments(1, 0, 1, bounds_valid=1)),
        ("bool_budget", TypeError, lambda: valid.arguments(True, 0, 1, bounds_valid=True)),
        ("float_budget", TypeError, lambda: bridge.budget_only_arguments(1.0, 0, 1)),
        ("negative_budget", OverflowError, lambda: bridge.budget_only_arguments(-1, 0, 1)),
        ("budget_overflow", OverflowError, lambda: bridge.budget_only_arguments(MAXIMUM + 1, 0, 1)),
        ("forged_upward_rounding", ValueError, lambda: bridge.PartitionBounds(Fraction(3, 2), Fraction(2), Fraction(1), 1, 2)),
        ("forged_downward_rounding", ValueError, lambda: bridge.PartitionBounds(Fraction(1), Fraction(3, 2), Fraction(1), 1, 2)),
        ("forged_nonfraction_source", TypeError, lambda: bridge.PartitionBounds(1, Fraction(2), Fraction(1), 1, 2)),
    ]
    report["rejections"] = []
    for name, expected, operation in cases:
        try:
            operation()
        except expected as error:
            report["rejections"].append({"name": name, "exception": type(error).__name__,
                                         "message": str(error)})
        else:
            raise RuntimeError("invalid input accepted: " + name)
    report["abi"] = []
    for budget in ((MAXIMUM, MAXIMUM, MAXIMUM), (0, 1, 0), (17, 3, 2)):
        for enabled in (False, True):
            args = valid.arguments(*budget, bounds_valid=enabled)
            require(args == (*budget, 2, 6, int(enabled)), "six-argument order changed")
            require(all(type(value) is int for value in args), "ABI integer type changed")
            require(tuple(json.loads(json.dumps(args))) == args, "raw integer JSON lost bits")
            report["abi"].append({"arguments_decimal": list(map(str, args))})
        args = bridge.budget_only_arguments(*budget)
        require(args == (*budget, 0, 0, 0), "budget-only quality branch became enabled")
        report["abi"].append({"arguments_decimal": list(map(str, args))})


def main():
    report = {"schema": "hepta.partition-quantization.finite-oracle.v1", "status": "starting",
              "python": sys.version, "optimize": sys.flags.optimize,
              "source_sha256": SOURCE_SHA256,
              "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "native_executed": False, "model_calls": 0, "rng_used": False,
              "external_bound_soundness_checked": False}
    code = 1
    try:
        require(sys.flags.optimize == 0, "optimized interpreter is outside the frozen protocol")
        bridge = load_bridge()
        finite_lattice(bridge, report)
        boundaries(bridge, report)
        rejection_and_abi(bridge, report)
        report["source_sha256_after"] = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        require(report["source_sha256_after"] == SOURCE_SHA256, "bridge changed during check")
        report["status"] = "passed"
        code = 0
    except BaseException:
        report["status"] = "failed"
        report["traceback"] = traceback.format_exc()
    print(json.dumps(report, separators=(",", ":"), allow_nan=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
