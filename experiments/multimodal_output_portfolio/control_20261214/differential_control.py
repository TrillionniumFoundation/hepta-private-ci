"""Compare the actual native Rust solver with complete-policy enumeration.

The executable is compiled separately. Missing native execution is BLOCKED,
never a Python substitute or a claimed Cargo integration test pass.
"""

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess
import time


def serialize(case):
    tokens = [len(case["states"]), case["budget_units"], case["horizon"], case["risk_aversion"] or 0]
    for state in case["states"]:
        tokens.extend([state["emit_utility"], state["emit_units"], len(state["refinements"])])
        for action in state["refinements"]:
            tokens.extend([action["cost_units"], action["utility_charge"], len(action["outcomes"])])
            for outcome in action["outcomes"]:
                tokens.extend([outcome["next_state"], outcome["probability"]])
    return " ".join(str(value) for value in tokens) + "\n"


def compare(case, output):
    rows = list(csv.DictReader(io.StringIO(output), delimiter="\t"))
    expected_keys = {(q["steps"], q["budget"], q["state"]) for q in case["queries"]}
    actual = {}
    for row in rows:
        key = (int(row["steps"]), int(row["budget"]), int(row["state"]))
        if key in actual:
            raise ValueError(f"duplicate native cell {key}")
        actual[key] = row
    if set(actual) != expected_keys:
        raise ValueError("native cells do not exactly cover oracle query cells")
    errors, failures = [], []
    for query in case["queries"]:
        key = (query["steps"], query["budget"], query["state"])
        row, expected = actual[key], query["expected"]
        if expected is None:
            if row["action"] != "infeasible" or row["value"] != "NA" or row["cost_units"] != "NA":
                failures.append({"cell": key, "expected": None, "actual": row})
            continue
        expected_action = expected["action"]
        state = case["states"][query["state"]]
        expected_cost = state["emit_units"]
        if expected_action == "refine":
            expected_action += ":" + str(expected["index"])
            expected_cost = state["refinements"][expected["index"]]["cost_units"]
        if row["action"] == "infeasible":
            failures.append({"cell": key, "expected": expected, "actual": row})
            continue
        value = float(row["value"])
        error = abs(value - expected["value"]) if math.isfinite(value) else None
        if error is not None:
            errors.append(error)
        if (row["action"] != expected_action or int(row["cost_units"]) != expected_cost
            or not math.isfinite(value)
            or not math.isclose(value, expected["value"], rel_tol=2e-12, abs_tol=2e-12)):
            failures.append({"cell": key, "expected": expected, "actual": row, "absolute_error": error})
    return {"name": case["name"], "queries": len(case["queries"]),
            "max_absolute_error": max(errors, default=0), "failures": failures}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--cases", type=Path, default=Path("CONTROL_CASES.json"))
    parser.add_argument("--output", type=Path, default=Path("DIFFERENTIAL_RESULTS.json"))
    arguments = parser.parse_args()
    binary = arguments.binary.resolve()
    started = time.monotonic()
    fixture = json.loads(arguments.cases.read_text())
    if not binary.is_file():
        result = {"schema": "hepta.generation-control.native-differential.v1", "status": "BLOCKED",
                  "reason": "Native binary unavailable; no native solver calls were executed.",
                  "binary": str(binary), "case_count": len(fixture["cases"]),
                  "planned_queries": sum(len(c["queries"]) for c in fixture["cases"]),
                  "executed_queries": 0, "cargo_integration_tests": "not executed"}
        arguments.output.write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result))
        raise SystemExit(2)
    results = []
    for case in fixture["cases"]:
        try:
            run = subprocess.run([str(binary)], input=serialize(case), text=True,
                                 capture_output=True, timeout=30, check=False)
            if run.returncode:
                results.append({"name": case["name"], "native_exit_code": run.returncode,
                                "stderr": run.stderr, "failures": ["native execution failed"]})
            else:
                result = compare(case, run.stdout)
                result["native_exit_code"] = run.returncode
                result["stderr"] = run.stderr
                results.append(result)
        except (KeyError, ValueError, OSError, subprocess.TimeoutExpired) as error:
            results.append({"name": case["name"], "failures": [str(error)]})
    directory = Path(__file__).resolve().parent
    source = directory.parents[2] / "codex-rs/hepta-ndu/src/generation_control.rs"
    failure_count = sum(len(case["failures"]) for case in results)
    result = {
        "schema": "hepta.generation-control.native-differential.v1",
        "status": "FAIL" if failure_count else "PASS",
        "binary": str(binary), "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "solver_source_sha256_at_execution": hashlib.sha256(source.read_bytes()).hexdigest(),
        "fixtures_sha256": hashlib.sha256(arguments.cases.read_bytes()).hexdigest(),
        "oracle": fixture["oracle"], "feasibility": fixture["feasibility"],
        "cargo_integration_tests": "not run by this runner",
        "absolute_tolerance": 2e-12, "relative_tolerance": 2e-12,
        "case_count": len(results), "planned_queries": sum(len(c["queries"]) for c in fixture["cases"]),
        "executed_queries": sum(case.get("queries", 0) for case in results),
        "failure_count": failure_count,
        "max_absolute_error": max((case.get("max_absolute_error", 0) for case in results), default=0),
        "cases": results, "elapsed_seconds": time.monotonic() - started,
    }
    arguments.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in (
        "status", "case_count", "executed_queries", "failure_count", "max_absolute_error", "elapsed_seconds"
    )}))
    raise SystemExit(1 if failure_count else 0)


if __name__ == "__main__":
    main()
