#!/usr/bin/env python3
"""Bounded integration witness: real exact solver -> protocol -> frozen HIA ELF.

Only the separately hash-verified artifact is loaded. This finite witness does
not replace the retained all-input model refinement or prove the exact solver.
"""
import argparse
import ctypes
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import sys

from fraction_protocol import prepare_verified_solver_result, summarize_native_minimum_comparison, U64

IMAGE_SHA256 = "f531eb2b78ac1ceb032657bf8a57f634851fe616ea8ae27c25d2470d84c91d2a"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--image", type=Path, default=Path(__file__).parent / "evidence/program.so")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 2**20, 512 * 2**20))
    source = args.solver.read_bytes()
    image = args.image.read_bytes()
    assert hashlib.sha256(image).hexdigest() == IMAGE_SHA256
    spec = importlib.util.spec_from_file_location("exact_edit_bridge_target", args.solver)
    solver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = solver
    spec.loader.exec_module(solver)
    library = ctypes.CDLL(str(args.image.resolve()))
    native = library.compare_rational_budget
    native.argtypes = [ctypes.c_uint64] * 4
    native.restype = ctypes.c_uint64
    scenarios = [
        ("minimum_half_exact_budget", [[0], [0]], [[1], [1]], [[1]], "1/2", 1),
        ("minimum_half_exceeds_budget", [[0], [0]], [[1], [1]], [[1]], "1/4", 0),
        ("zero_edit_zero_budget", [[0], [0]], [[1], [1]], [[0]], "0", 1),
        ("nonreduced_budget_is_reduced_losslessly", [[0], [0]], [[1], [1]], [[1]], "4294967296/8589934592", 1),
        ("feasible_minimum_denominator_outside_u32", [[0]], [[65536]], [[1]], "1", 3),
        ("feasible_budget_denominator_outside_u32", [[0]], [[1]], [[1]], "1/4294967296", 3),
        ("feasible_minimum_numerator_outside_u32", [[0]], [[1]], [[4294967295]], "1", 3),
        ("minimum_larger_than_u64_no_dispatch", [[0]], [[1]], [[4294967296]], "1", None),
        ("budget_larger_than_u64_no_dispatch", [[0]], [[1]], [[1]], str(2**64), None),
        ("infeasible_constraints_no_dispatch", [[1]], [[1]], [[1]], "1", None),
    ]
    results = []
    for name, f, x, y, budget, expected in scenarios:
        solved = solver.solve_edit(f, x, y, budget_squared=budget)
        prepared = prepare_verified_solver_result(solved)
        actual = None
        if prepared["dispatch"]:
            words = [int(w) for w in prepared["arguments_decimal"]]
            assert all(0 <= w <= U64 for w in words)
            actual = int(native(*words))
            assert actual == expected, (name, actual, expected)
            if actual in (0, 1):
                assert bool(actual) == (Fraction(solved["minimum_norm_squared"]) <= Fraction(budget))
        else:
            assert expected is None
        results.append({"name": name, "input": {"F": f, "X": x, "Y": y, "budget_squared": budget},
                        "solver_result": solved, "prepared": prepared, "native_status": actual,
                        "comparison": None if actual is None else summarize_native_minimum_comparison(actual), "passed": True})
    fixture = solver.solve_edit([[0]], [[1]], [[1]], budget_squared="1")
    rejected = []
    for bad in [True, 0.5, "-1"]:
        try:
            prepare_verified_solver_result(fixture, bad)
        except (TypeError, ValueError) as error:
            rejected.append({"input_repr": repr(bad), "error_type": type(error).__name__})
        else:
            raise AssertionError("lossy/invalid input was accepted")
    result = {"schema": "hepta.rational-budget.solver-bridge-witness.v1", "passed": True,
              "solver_sha256": hashlib.sha256(source).hexdigest(), "native_image_sha256": IMAGE_SHA256,
              "python": platform.python_version(), "platform": {"system": platform.system(), "machine": platform.machine()},
              "scenario_count": len(results), "native_calls": sum(r["native_status"] is not None for r in results),
              "pre_dispatch_rejections": rejected, "scenarios": results,
              "adoption_performed": False, "universal_solver_correctness_proved": False,
              "stored_edit_verification_still_required": True,
              "future_trajectory_protection_proved": False, "rsi_proved": False}
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ["passed", "scenario_count", "native_calls", "solver_sha256", "native_image_sha256"]}))


if __name__ == "__main__":
    main()
