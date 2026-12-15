"""Compare admission with the actual Rust Bellman solver, not a copied predicate."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

from reference import admits


def model_input(case):
    successors = case["successor_emit_costs"]
    tokens = [len(successors) + 1, case["budget"], 1, 0,
              0, case["current_emit_cost"], 1, case["refine_cost"], 0, len(successors)]
    for index in range(len(successors)):
        tokens.extend([index + 1, 1 / len(successors)])
    for cost in successors:
        tokens.extend([1, cost, 0])
    return " ".join(map(str, tokens)) + "\n"


def valid_model(case):
    costs = [case["current_emit_cost"], case["refine_cost"], *case["successor_emit_costs"]]
    return (0 <= case["budget"] <= 4096 and 1 <= len(case["successor_emit_costs"]) <= 16
            and all(1 <= cost <= 4096 for cost in costs))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("CASES.json"))
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    fixture = json.loads(arguments.cases.read_text())
    rows = []
    for case in fixture["cases"]:
        expected = admits(case["budget"], case["current_emit_cost"], case["refine_cost"], case["successor_emit_costs"])
        run = subprocess.run([str(arguments.binary)], input=model_input(case), text=True,
                             capture_output=True, timeout=30, check=False)
        profile_valid = valid_model(case)
        result = {"name": case["name"], "expected": expected, "profile_valid": profile_valid,
                  "native_exit_code": run.returncode, "stdout_sha256": hashlib.sha256(run.stdout.encode()).hexdigest()}
        if not profile_valid:
            result.update(native_admitted=False, diagnostic=run.stderr.strip(),
                          passed=not expected and run.returncode != 0 and not run.stdout)
        elif run.returncode:
            result.update(native_admitted=None, diagnostic=run.stderr.strip(), passed=False)
        else:
            table = list(csv.DictReader(io.StringIO(run.stdout), delimiter="\t"))
            selected = [row for row in table if row["steps"] == "1" and row["budget"] == str(case["budget"]) and row["state"] == "0"]
            admitted = len(selected) == 1 and selected[0]["action"] == "refine:0"
            complete = len(table) == 2 * (case["budget"] + 1) * (len(case["successor_emit_costs"]) + 1)
            result.update(native_admitted=admitted, table_rows=len(table), table_complete=complete,
                          chosen_action=selected[0]["action"] if len(selected) == 1 else None,
                          passed=complete and len(selected) == 1 and admitted == expected)
        rows.append(result)
    result = {"schema": "hepta.reserve-admission.rust-comparison.v1",
              "status": "PASS" if all(row["passed"] for row in rows) else "FAIL",
              "binary_sha256": hashlib.sha256(arguments.binary.read_bytes()).hexdigest(),
              "fixture_sha256": hashlib.sha256(arguments.cases.read_bytes()).hexdigest(),
              "case_count": len(rows), "valid_models": sum(row["profile_valid"] for row in rows),
              "invalid_profile_rejections": sum(not row["profile_valid"] for row in rows), "cases": rows,
              "construction": "H=1, current emit utility=0, successors emit utility=1, refinement charge=0. Thus refine is uniquely better exactly when admitted."}
    arguments.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ["status", "case_count", "valid_models", "invalid_profile_rejections"]}))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
