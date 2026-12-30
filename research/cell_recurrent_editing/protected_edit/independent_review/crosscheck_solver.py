#!/usr/bin/env python3
"""Cross-check exact_edit against hand fixtures and an independent Fraction oracle."""

import argparse
import hashlib
import importlib.util
import json
import struct
import sys
from fractions import Fraction as Q
from pathlib import Path

from minimum_norm_edit_oracle import (
    build_fixtures, canonical, check_candidate, fixture, matrix, product,
    quantize_grid, subtract, verify_fixture, zeros,
)


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
SOLVER_PATH = PROJECT / "exact_edit.py"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load_solver():
    spec = importlib.util.spec_from_file_location("reviewed_hepta_exact_edit", SOLVER_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def validate_witness(item, result):
    shape = item["shape"]
    d, p, n, r = (shape[k] for k in ("d", "p", "n", "r"))
    f, x, y = (matrix(item[key], rows, cols) for key, rows, cols in
               (("F", d, p), ("X", d, n), ("Y", r, n)))
    witness = result["witness"]
    v = matrix([[q] for q in witness["target_relation"]], n, 1)
    c = matrix([[q] for q in witness["protected_relation"]], p, 1)
    xv, fc = product(x, v, d, n, 1), product(f, c, d, p, 1)
    yv = product(y, v, r, n, 1)
    require(xv == fc, "returned relation does not satisfy X v = F c")
    require(yv != zeros(r, 1), "returned relation has Y v = 0")
    require(matrix(witness["nonzero_target_change"], r, 1) == yv,
            "returned contradiction differs from direct multiplication")


def run_exact_case(solver, item):
    verify_fixture(item)
    expected = item["expected"]
    result = solver.solve_edit(item["F"], item["X"], item["Y"])
    require(result["shape"] == item["shape"], "returned shape differs")
    require(result["constraints_feasible"] is expected["feasible"], "feasibility mismatch")
    require(result["adoption_performed"] is False, "reference unexpectedly claims adoption")
    require(result["budget_checked"] is False and result["within_budget"] is None,
            "absent budget must remain unassessed")
    if not expected["feasible"]:
        require(result["status"] == "constraints_infeasible", "wrong infeasible status")
        require(result["delta"] is None and result["minimum_norm_squared"] is None,
                "infeasible problem returned a successful edit")
        validate_witness(item, result)
        return {"id": item["id"], "passed": True, "returned": result,
                "returned_witness_independently_checked": True, "budget_runs": []}

    checked = check_candidate(item, result["delta"])
    require(checked["feasible"] and checked["minimum"], "returned edit is not the exact minimum")
    r, d = item["shape"]["r"], item["shape"]["d"]
    require(matrix(result["delta"], r, d) == matrix(expected["delta"], r, d),
            "returned edit differs from the unique hand minimum")
    require(Q(result["minimum_norm_squared"]) == Q(expected["minimum_norm_squared"]),
            "reported minimum norm differs")
    require(result["status"] == "feasible", "unexpected unbudgeted feasible status")
    budget_runs = []
    for budget in expected["budgets"]:
        budget_result = solver.solve_edit(item["F"], item["X"], item["Y"],
                                          budget_squared=budget["squared"])
        require(budget_result["constraints_feasible"] is True, "budget changed exact feasibility")
        require(budget_result["budget_checked"] is True, "provided budget was not checked")
        require(budget_result["within_budget"] is budget["within"], "budget boundary mismatch")
        status = "feasible" if budget["within"] else "budget_exceeded"
        require(budget_result["status"] == status, "budget status mismatch")
        require(matrix(budget_result["delta"], r, d) == matrix(expected["delta"], r, d),
                "budget run changed the exact mathematical minimum")
        budget_runs.append({"squared": budget["squared"], "returned": budget_result})
    return {"id": item["id"], "passed": True, "returned": result,
            "independent_candidate_check": checked, "budget_runs": budget_runs}


def validate_stored(solver, item, old_values, new_values, budget):
    verify_fixture(item)
    shape = item["shape"]
    r, d = shape["r"], shape["d"]
    old, new = matrix(old_values, r, d), matrix(new_values, r, d)
    effective = subtract(new, old, r, d)
    independent = check_candidate(item, effective)
    within = Q(independent["norm_squared"]) <= Q(budget)
    expected_pass = independent["feasible"] and within
    result = solver.verify_stored_edit(item["F"], item["X"], item["Y"],
                                       canonical(old), canonical(new), budget_squared=budget)
    require(matrix(result["effective_delta"], r, d) == effective, "effective stored delta mismatch")
    require(result["protection_residual"] == independent["protection_residual"],
            "stored protection residual mismatch")
    require(result["target_residual"] == independent["target_residual"],
            "stored target residual mismatch")
    require(Q(result["norm_squared"]) == Q(independent["norm_squared"]), "stored norm mismatch")
    require(result["within_budget"] is within, "stored budget mismatch")
    require(result["candidate_passed"] is expected_pass, "stored candidate acceptance mismatch")
    require(result["quantized_domain_global_feasibility"] == "not_assessed",
            "candidate check incorrectly claims quantized-domain global feasibility")
    require(result["adoption_performed"] is False, "stored check unexpectedly claims adoption")
    return result


def run_quantization(solver, items):
    by_id = {item["id"]: item for item in items}
    reports = []
    q1 = by_id["Q01_exact_before_quantization"]
    rounded = quantize_grid(q1["expected"]["delta"], "1/4")
    first = validate_stored(solver, q1, [[0, 0]], rounded, "1")
    require(first["candidate_passed"] is False, "Q01 should reject")
    reports.append({"id": "Q01_protection_and_target_failure", "passed": True, "returned": first})

    q2 = by_id["Q02_exact_before_quantization"]
    rounded = quantize_grid(q2["expected"]["delta"], "1/4")
    failed = validate_stored(solver, q2, [[0, 0, 0]], rounded, "1")
    alternate = validate_stored(solver, q2, [[0, 0, 0]], [[0, "1/2", "1/4"]], "1")
    require(failed["candidate_passed"] is False and alternate["candidate_passed"] is True,
            "Q02 failed/alternative candidate distinction lost")
    reports.append({"id": "Q02_other_grid_solution_exists", "passed": True,
                    "rounded": failed, "alternative": alternate})

    rounded = quantize_grid(q2["expected"]["delta"], "1/2")
    over = validate_stored(solver, q2, [[0, 0, 0]], rounded, "11/50")
    require(over["candidate_passed"] is False and over["within_budget"] is False,
            "Q03 should reject on budget")
    reports.append({"id": "Q03_equations_pass_budget_fails", "passed": True, "returned": over})

    scalar = fixture("binary32_scalar", [[]], [[1]], [[1]], [[1]], [[1]], [[]], 1, [(1, True)])
    old = 2**24
    stored = struct.unpack("f", struct.pack("f", old + 1))[0]
    lost = validate_stored(solver, scalar, [[old]], [[Q.from_float(stored)]], "1")
    require(lost["effective_delta"] == [["0"]] and lost["candidate_passed"] is False,
            "Q04 lost actual stored increment was accepted")
    reports.append({"id": "Q04_stored_addition_loses_edit", "passed": True, "returned": lost})

    overflow_rejected = False
    try:
        solver.verify_stored_edit([[]], [[1]], [[1]], [[0]], [["Infinity"]], budget_squared="1")
    except (TypeError, ValueError, OverflowError):
        overflow_rejected = True
    require(overflow_rejected, "Q05 nonfinite stored weight was accepted")
    eps = Q(1, 2**150)
    small_stored = struct.unpack("f", struct.pack("f", float(eps)))[0]
    tiny = fixture("binary32_underflow", [[]], [[1]], [[eps]], [[eps]], [[eps]], [[]], eps * eps)
    underflow = validate_stored(solver, tiny, [[0]], [[Q.from_float(small_stored)]], "1")
    require(underflow["candidate_passed"] is False, "Q05 underflow lost target was accepted")
    reports.append({"id": "Q05_nonfinite_and_underflow", "passed": True,
                    "nonfinite_rejected": overflow_rejected, "underflow": underflow})

    ties = []
    for wanted in (Q(1, 8), Q(3, 8), -Q(1, 8), -Q(3, 8)):
        item = fixture("quarter_grid_tie", [[]], [[1]], [[wanted]], [[wanted]], [[wanted]], [[]],
                       wanted * wanted)
        actual = quantize_grid([[wanted]], "1/4")
        checked = validate_stored(solver, item, [[0]], actual, "1")
        require(checked["candidate_passed"] is False, "Q06 changed tie target was accepted")
        ties.append({"wanted": str(wanted), "stored": canonical(actual), "returned": checked})
    reports.append({"id": "Q06_actual_tie_outputs", "passed": True, "tie_cases": ties})
    return reports


def main():
    if not __debug__:
        raise RuntimeError("Run without -O; independent oracle assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PROJECT / "evidence" / "independent_crosscheck.json")
    args = parser.parse_args()
    before = hashlib.sha256(SOLVER_PATH.read_bytes()).hexdigest()
    solver = load_solver()
    items = build_fixtures()
    exact = []
    for item in items:
        try:
            exact.append(run_exact_case(solver, item))
        except Exception as exc:
            exact.append({"id": item["id"], "passed": False,
                          "error_type": type(exc).__name__, "error": str(exc)})
    try:
        quantization = run_quantization(solver, items)
    except Exception as exc:
        quantization = [{"passed": False, "error_type": type(exc).__name__, "error": str(exc)}]
    after = hashlib.sha256(SOLVER_PATH.read_bytes()).hexdigest()
    all_passed = before == after and all(x["passed"] for x in exact + quantization)
    report = {
        "schema": "hepta.research.independent-protected-edit-review.v1",
        "solver_source_sha256": before, "solver_source_unchanged_during_run": before == after,
        "python": sys.version.split()[0],
        "method": "Hand fixtures: original constraints plus exact Fraction dual identities; no pseudoinverse oracle",
        "exact_case_count": len(exact), "quantization_case_count": len(quantization),
        "budget_call_count": sum(len(x.get("budget_runs", [])) for x in exact),
        "all_checks_passed": all_passed, "exact_cases": exact, "quantization_cases": quantization,
        "scope": "Frozen rational readout and supplied stored weights; no native HIA or actual model adoption",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                     ("solver_source_sha256", "exact_case_count", "quantization_case_count",
                      "budget_call_count", "all_checks_passed")}, ensure_ascii=False))
    if not all_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
