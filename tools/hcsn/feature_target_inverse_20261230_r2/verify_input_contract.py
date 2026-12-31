"""Bounded input-contract regression; no new financial point queries."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import solver as S

HERE = Path(__file__).resolve().parent
ORIGINAL_SOLVER_SHA256 = "5acf396251029df5e11a5f22fe82f9bec4c7662c27d8b577d7ee81a93e907fe3"
ORIGINAL_RESULTS_SHA256 = "bd190c2661e96057f667455fc74e423061e03882e52b11e4fc42f8cb086f2c0a"
OUTSIDE = "0.000010000000000000000000000000000000000000000000000001"
INSIDE = "0.000009999999999999999999999999999999999999999999999999"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class NoQueryOracle:
    @property
    def calls(self):
        raise AssertionError("The out-of-box input reached the numerical oracle")


def run(execution_id):
    started = time.perf_counter()
    solver_source = (HERE / "solver.py").read_bytes()
    restored = solver_source.replace(
        b"return all(Decimal(v).copy_abs() <= Decimal(RHO) for v in z)",
        b"return all(abs(Decimal(v)) <= Decimal(RHO) for v in z)")
    raw = (HERE / "RESULTS.json").read_bytes()
    if sha(raw) != ORIGINAL_RESULTS_SHA256:
        raise ValueError("The original Colab result differs")
    original = json.loads(raw)
    engine = S.TargetInverse.__new__(S.TargetInverse)
    engine.oracle = NoQueryOracle()
    cases = []
    with localcontext() as context:
        context.prec = 28
        legacy_false_acceptance = abs(Decimal(OUTSIDE)) <= Decimal(S.RHO)
    for precision in (6, 28, 80):
        with localcontext() as context:
            context.prec = precision
            for sign, index in (("", 0), ("-", 6)):
                outside = list(S.ZERO); outside[index] = sign + OUTSIDE
                boundary = list(S.ZERO); boundary[index] = sign + S.RHO
                inside = list(S.ZERO); inside[index] = sign + INSIDE
                rejected, error = False, None
                try:
                    engine.solve(["0"] * 7, initial=outside)
                except ValueError as exc:
                    rejected, error = True, str(exc)
                except Exception as exc:
                    error = type(exc).__name__ + ": " + str(exc)
                cases.append({
                    "decimal_precision": precision, "sign": sign or "+", "index": index,
                    "strictly_outside": Decimal(sign + OUTSIDE).copy_abs() > Decimal(S.RHO),
                    "outside_in_box": S.in_box(outside), "boundary_in_box": S.in_box(boundary),
                    "inside_in_box": S.in_box(inside), "solve_rejected_before_oracle": rejected,
                    "exception": error})
    original_points = [row["coordinates"] for row in original["oracle_calls"]]
    solutions = json.loads((HERE / "SOLUTIONS.json").read_text())
    traces = [point["coordinates"] for row in solutions["results"]
              for point in row["result"]["trace"]]
    unchanged_points = all(S.in_box(point) for point in original_points + traces)
    maximum = max(Decimal(value).copy_abs() for point in original_points + traces for value in point)
    checks = {
        "old_decimal_abs_rounding_counterexample_observed": bool(legacy_false_acceptance),
        "only_admission_absolute_value_changed": sha(restored) == ORIGINAL_SOLVER_SHA256,
        "outside_rejected_at_all_three_context_precisions": all(row["strictly_outside"] and not row["outside_in_box"] for row in cases),
        "exact_boundary_and_strict_inside_remain_admissible": all(row["boundary_in_box"] and row["inside_in_box"] for row in cases),
        "public_solve_rejects_before_any_oracle_access": all(row["solve_rejected_before_oracle"] for row in cases),
        "original_21_queries_and_saved_traces_keep_same_domain_decision": len(original_points) == 21 and unchanged_points,
    }
    return {
        "schema": "hepta.hcsn.target-inverse.input-contract.v1",
        "execution_id": execution_id,
        "provider": "ROG CPU; input-contract regression only",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "original_execution_id": original["execution_id"],
        "original_source_commit": original["source_commit"],
        "original_results_sha256": sha(raw),
        "source_sha256": {"solver.py": sha(solver_source), "verify_input_contract.py": sha(Path(__file__).read_bytes())},
        "rounding_counterexample": OUTSIDE, "decimal_contexts": [6, 28, 80],
        "cases": cases, "original_point_count": len(original_points),
        "original_trace_point_count": len(traces), "maximum_original_coordinate_absolute": str(maximum),
        "new_financial_point_queries": 0, "new_target_solves": 0,
        "scope": "New input-only execution. The Colab numerical qualification remains bound to its original source commit; no numerical rerun or performance comparison is claimed.",
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "elapsed_seconds": time.perf_counter() - started,
        "checks": checks, "accepted": all(checks.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Refuse overwriting input-contract evidence")
    result = run(args.execution_id)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["accepted"] else 1)
