"""Separately frozen pure-integer four-branch residual micro experiment.

It reuses the declared field and residual algorithm, but implements all
interval arithmetic and formal-series operations with Python integers.
This is not the unexecuted Arb experiment and never overwrites its files.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

from arb_taylor_micro import BranchField, enclose_defect, numpy_reference, polynomial_grid, sha
from dyadic_interval_series import (BITS, UNIT, COUNTS, DyadicBall, DyadicSeries,
                                    reset_counts)


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def exact_bounds(value):
    return F(value.lo, UNIT), F(value.hi, UNIT)


def contains(value, low, high):
    actual_low, actual_high = exact_bounds(value)
    return actual_low <= low <= high <= actual_high


def exp_reference(value, degree):
    """Independent rational Taylor enclosure; no floating exp call."""
    value = F(value)
    term = total = F(1)
    for k in range(1, degree+1):
        term *= value/k
        total += term
    ratio = abs(value)/F(degree+2)
    if ratio >= 1:
        raise ValueError("reference exponential tail ratio must be below1")
    tail = abs(term*value/(degree+1))/(1-ratio)
    return total-tail, total+tail


def backend_qualification(protocol):
    spec = protocol["backend_qualification"]
    arithmetic = []
    for case in spec["rational_interval_pairs"]:
        ranges = [[F(v) for v in row] for row in case]
        intervals = [DyadicBall((a+b)/2, (b-a)/2) for a, b in ranges]
        a, b = intervals
        alo, ahi = exact_bounds(a)
        blo, bhi = exact_bounds(b)
        products = [x*y for x in (alo, ahi) for y in (blo, bhi)]
        checks = {"addition": contains(a+b, alo+blo, ahi+bhi),
                  "subtraction": contains(a-b, alo-bhi, ahi-blo),
                  "multiplication": contains(a*b, min(products), max(products))}
        if blo <= 0 <= bhi:
            try:
                a/b
            except ZeroDivisionError:
                checks["zero_denominator_rejected"] = True
            else:
                checks["zero_denominator_rejected"] = False
        else:
            quotients = [x/y for x in (alo, ahi) for y in (blo, bhi)]
            checks["division"] = contains(a/b, min(quotients), max(quotients))
        arithmetic.append({"rational_inputs": case, "checks": checks,
                           "pass": all(checks.values())})
    exponentials = []
    for raw in spec["scalar_exp_arguments_rational"]:
        low, high = exp_reference(F(raw), spec["independent_exp_reference_degree"])
        result = DyadicBall(raw).exp()
        exponentials.append({"argument_rational": raw, "pass": contains(result, low, high),
                             "exact_output_lower_integer": str(result.lo),
                             "exact_output_upper_integer": str(result.hi)})
    order = spec["series_order"]
    a, b = F(spec["series_exp_constant_rational"]), F(spec["series_exp_linear_rational"])
    low, high = exp_reference(a, spec["independent_exp_reference_degree"])
    exponential = DyadicSeries([DyadicBall(a), DyadicBall(b)], prec=order).exp()
    scale, exp_pass = F(1), []
    for k, result in enumerate(exponential.coeffs()):
        if k:
            scale *= b/k
        endpoints = [scale*low, scale*high]
        exp_pass.append(contains(result, min(endpoints), max(endpoints)))
    c = F(spec["series_inverse_ratio_rational"])
    inverse = DyadicSeries([1, DyadicBall(-c)], prec=order).inv()
    inverse_pass = [contains(value, c**k, c**k) for k, value in enumerate(inverse.coeffs())]
    checks = {"all_directed_arithmetic_cases": all(row["pass"] for row in arithmetic),
              "all_scalar_exponentials": all(row["pass"] for row in exponentials),
              "all_formal_exp_coefficients": all(exp_pass),
              "all_formal_inverse_coefficients": all(inverse_pass)}
    return {"pass": all(checks.values()), "checks": checks, "arithmetic": arithmetic,
            "scalar_exponentials": exponentials, "series_exp_coefficients_pass": exp_pass,
            "series_inverse_coefficients_pass": inverse_pass,
            "counts": dict(COUNTS),
            "scope": "Predeclared rational formula checks; these support the arithmetic implementation and are separate from the mathematical proof of directed rounding and series recurrences."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(args.protocol.read_text())
    began, cpu_began = time.perf_counter(), time.process_time()
    records, fatal, qualification = [], None, None

    def checkpoint(kind, record):
        wall, cpu = time.perf_counter()-began, time.process_time()-cpu_began
        with (args.output_dir/"progress.jsonl").open("a") as stream:
            stream.write(json.dumps({"kind": kind, "seconds": wall, "cpu_seconds": cpu,
                                     "record": record}, allow_nan=False)+"\n")
            stream.flush()
        print(json.dumps({"kind": kind, "seconds": wall, "cpu_seconds": cpu, **record}), flush=True)
        if wall > protocol["cooperative_seconds"] or cpu > protocol["cpu_seconds_limit"]:
            raise TimeoutError("frozen local integer-backend micro budget")

    try:
        for name, expected in protocol["source_sha256"].items():
            if sha(ROOT/name) != expected:
                raise ValueError("frozen integer micro source changed: "+name)
        if BITS != protocol["precision_bits"] or BITS != protocol["coefficient_grid_bits"]:
            raise ValueError("same fixed384-bit endpoint and coefficient grids required")
        if sha(HERE/"arb_taylor_micro_protocol_v1.json") != protocol["original_arb_protocol_sha256"]:
            raise ValueError("original Arb identity changed")
        reset_counts()
        qualification = backend_qualification(protocol)
        with (args.output_dir/"backend_qualification.json").open("x") as stream:
            json.dump(qualification, stream, indent=2, allow_nan=False)
            stream.write("\n")
        checkpoint("backend_qualification", {"pass": qualification["pass"]})
        if not qualification["pass"]:
            raise ArithmeticError("predeclared integer arithmetic qualification failed")
        table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
        target, step = F(protocol["pure_branch_defect_target_rational"]), F(protocol["step_rational"])
        for case in protocol["cases"]:
            start, cpu_start = time.perf_counter(), time.process_time()
            reset_counts()
            try:
                initial = [F(v) for v in case["exact_transformed_initial_state_rational"]]
                field = BranchField(table, protocol["parameters"], DyadicBall, DyadicSeries)
                congruence = numpy_reference(field, initial, case["branch"], protocol)
                generation_start = time.perf_counter()
                grid = polynomial_grid(field, initial, case["branch"], protocol["degree"],
                                       step, protocol["coefficient_grid_bits"], checkpoint)
                generation_seconds = time.perf_counter()-generation_start
                bound_start = time.perf_counter()
                bounds = enclose_defect(field, grid, case["branch"], protocol["degree"],
                                       step, protocol["coefficient_grid_bits"])
                bound_seconds = time.perf_counter()-bound_start
                value = bounds["uniform_weighted_physical_defect_bound"]
                bound = F(int(value["numerator"]), int(value["denominator"]))
                checks = {"same_field_numpy_formula": congruence["pass"],
                          "entire_path_inside_proof_box": bounds["whole_polynomial_inside_proof_box"],
                          "entire_path_inside_declared_analytic_branch": bounds["whole_polynomial_inside_single_analytic_branch"],
                          "uniform_defect_below_frozen_target": bound <= target}
                row = {"name": case["name"], "complete": True, "pass": all(checks.values()),
                       "checks": checks, "case": case, "bounds": bounds,
                       "binary64_formula_check": congruence,
                       "coefficient_grid_bits": protocol["coefficient_grid_bits"],
                       "exact_coefficient_integer_rows": [[str(n) for n in values] for values in grid],
                       "exact_endpoint_grid_integers": [str(sum(values)) for values in grid],
                       "generation_seconds": generation_seconds, "bound_seconds": bound_seconds,
                       "field_series_evaluations": field.calls}
            except Exception as error:
                row = {"name": case["name"], "complete": False, "pass": False,
                       "error_type": type(error).__name__, "error": str(error),
                       "traceback": traceback.format_exc()}
            row.update(seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu_start,
                       integer_operation_counts=dict(COUNTS))
            path = args.output_dir/(case["name"]+".json")
            with path.open("x") as stream:
                json.dump(row, stream, indent=2, allow_nan=False)
                stream.write("\n")
            records.append({"name": case["name"], "pass": row["pass"], "complete": row["complete"],
                            "seconds": row["seconds"], "cpu_seconds": row["cpu_seconds"],
                            "sha256": sha(path), "path": path.name})
            checkpoint("case_complete", records[-1])
    except Exception as error:
        fatal = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    complete = len(records) == len(protocol["cases"]) and fatal is None
    result = {"schema": "hcsn-dyadic-four-branch-defect-micro-v1", "complete": complete,
              "pass": complete and all(row["pass"] for row in records), "records": records,
              "backend_qualification_pass": bool(qualification and qualification["pass"]),
              "runtime": {"python": platform.python_version(), "backend": "pure Python exact-integer directed intervals",
                          "endpoint_fraction_bits": BITS, "coefficient_fraction_bits": BITS,
                          "Arb_imported": False, "location": "local scratch, separate from official speech host"},
              "fatal": fatal, "protocol_sha256": sha(args.protocol),
              "source_sha256": protocol["source_sha256"], "seconds": time.perf_counter()-began,
              "cpu_seconds": time.process_time()-cpu_began,
              "training_executed": False, "full_return_map_computed": False,
              "whole_cycle_integrated": False, "periodic_orbit_existence_proven": False,
              "scope": "Separate integer-backend implementation of the same four predeclared short paths/residual test; not the pending Arb experiment. No full orbit, seam localization, center correction, matrix propagation or periodic-orbit conclusion."}
    if (args.output_dir/"backend_qualification.json").exists():
        result["backend_qualification_sha256"] = sha(args.output_dir/"backend_qualification.json")
    with (args.output_dir/"summary.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("complete", "pass", "seconds", "cpu_seconds", "fatal")}), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
