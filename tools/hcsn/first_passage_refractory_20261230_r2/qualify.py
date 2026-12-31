"""Frozen bounded checks for initial gap, reset gap and physical refractory time."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import uuid
import mpmath as mp
import numpy as np
import model as M

HERE = Path(__file__).resolve().parent
PANEL = [
    (".4", ".8", "-.4", ".8", ".2", "1.7"),
    ("1.1", ".6", "0", ".9", ".15", "2.2"),
    (".6", "1.1", ".4", ".7", ".3", "2.6"),
    (".25", ".5", "-.6", "1", ".1", "3"),
    ("1.25", "1.25", ".6", ".6", ".5", ".2"),
    (".7", ".9", "-.2", ".8", ".4", ".2"),
]
SWITCH = (".4", ".6", "-.3", ".8", ".25", "1")


def kernel(distance, mu, sigma, available):
    if available <= 0:
        return mp.mpf(0), mp.mpf(0)
    z1 = (distance+mu*available)/(sigma*mp.sqrt(available))
    z2 = (distance-mu*available)/(sigma*mp.sqrt(available))
    mean = (mp.erfc(z1/mp.sqrt(2))
            + mp.exp(-2*mu*distance/sigma**2)*mp.erfc(z2/mp.sqrt(2)))/2
    rate = distance*mp.exp(-z1*z1/2)/(sigma*mp.sqrt(2*mp.pi)*available**mp.mpf("1.5"))
    return mean, rate


def reference(values, budget):
    x0, a, mu, sigma, delay, final = values
    result = [mp.mpf(0), mp.mpf(0)]
    for k in range(31):
        available = final-k*delay
        if available > 0:
            budget.tick("reference_terms")
            row = kernel(x0+k*a, mu, sigma, available)
            result = [left+right for left, right in zip(result, row)]
    return tuple(result)


def reference_derivatives(parameters, budget):
    values = tuple(mp.mpf(v) for v in parameters)
    output = reference(values, budget)
    derivative = [[], []]
    for row in range(2):
        for column in range(6):
            def changed(value):
                other = list(values)
                other[column] = value
                return reference(other, budget)[row]
            derivative[row].append(mp.diff(changed, values[column]))
    return dict(zip(M.LABELS, output+tuple(derivative[0])+tuple(derivative[1])))


def endpoints(text):
    lo, hi = text[1:-1].split(",")
    return mp.mpf(lo), mp.mpf(hi)


def recorded_interval(text):
    lo, hi = text[1:-1].split(",")
    return mp.iv.mpf([lo, hi])


def compare(result, expected):
    rows = {}
    for name in M.LABELS:
        lower, upper = endpoints(result["enclosures"][name])
        value = expected[name]
        error = abs(mp.mpf(result["outputs"][name])-value)
        rows[name] = {"reference": mp.nstr(value, 85),
                      "inside_recorded_enclosure": bool(lower <= value <= upper),
                      "returned_error": mp.nstr(error, 30),
                      "within_reported_error": bool(error <= result["absolute_error_upper"][name])}
    return {"components": rows,
            "passed": all(v["inside_recorded_enclosure"] and v["within_reported_error"] for v in rows.values())}


def convolution(budget):
    rows = []
    for digits in (40, 60):
        with mp.workdps(digits):
            x0, a, mu, sigma, available = map(mp.mpf, (".4", ".8", "-.4", ".8", "1.5"))
            before = budget.counts["quadrature_nodes"]
            start = time.perf_counter()
            output, errors = [], []
            for channel in (0, 1):
                def integrand(s):
                    budget.tick("quadrature_nodes")
                    return kernel(x0, mu, sigma, s)[1]*kernel(a, mu, sigma, available-s)[channel]
                value, error = mp.quad(integrand, [0, available/4, available/2, 3*available/4, available], error=True)
                output.append(value)
                errors.append(error)
            expected = kernel(x0+a, mu, sigma, available)
            rows.append({"digits": digits, "values": [mp.nstr(v, digits) for v in output],
                         "error_estimates_not_bounds": [mp.nstr(v, 15) for v in errors],
                         "formula_differences": [mp.nstr(abs(v-w), 25) for v,w in zip(output, expected)],
                         "nodes": budget.counts["quadrature_nodes"]-before,
                         "seconds": time.perf_counter()-start})
    differences = [abs(mp.mpf(a)-mp.mpf(b)) for a,b in zip(rows[0]["values"], rows[1]["values"])]
    passed = all(mp.mpf(e) <= mp.mpf("1e-28") for row in rows for e in row["formula_differences"])
    return {"precisions": rows, "precision_change": [mp.nstr(v, 25) for v in differences],
            "passed": bool(passed and max(differences) <= mp.mpf("1e-28"))}


def invalid_controls(operator):
    ordinary = np.array([.6, .8, -.3, .8, .2, 1.7])
    probes = [("complex_nonzero", ordinary.astype(complex)+1j),
              ("complex_zero", ordinary.astype(np.complex64)),
              ("nan", [.6, .8, np.nan, .8, .2, 1.7]),
              ("infinity", [.6, .8, -.3, np.inf, .2, 1.7]),
              ("boolean", [True, .8, -.3, .8, .2, 1.7]),
              ("shape", ordinary.reshape(2,3)), ("short", ordinary[:5])]
    for index, name in ((0,"x0"),(1,"a"),(3,"sigma"),(4,"h")):
        for value in (0, -1):
            row = ordinary.copy()
            row[index] = value
            probes.append((name+"_"+str(value), row))
    for index, value, name in ((5,-1,"negative_time"),(5,4,"late_time"),(0,.2,"small_initial_gap"),
                               (1,1.3,"large_reset"),(2,.7,"large_drift"),(4,.6,"large_delay")):
        row = ordinary.copy()
        row[index] = value
        probes.append((name, row))
    before = operator.budget.counts["interval_terms"]
    rows = []
    def attempt(name, call):
        try:
            call()
        except ValueError as error:
            rows.append({"name": name, "rejected": True, "exception": str(error)})
        except Exception as error:
            rows.append({"name": name, "rejected": False, "exception": type(error).__name__+": "+str(error)})
        else:
            rows.append({"name": name, "rejected": False})
    for name, values in probes:
        attempt(name, lambda values=values: operator.evaluate(values))
    for name, value in (("complex_tolerance", np.complex128(1e-12)), ("nan_tolerance", np.nan),
                        ("zero_tolerance", 0)):
        attempt(name, lambda value=value: operator.evaluate(ordinary, tolerance=value))
    for name, value in (("bool_depth", True), ("complex_depth", 2+0j), ("fraction_depth", 2.5),
                        ("zero_depth", 0), ("large_depth", 65)):
        attempt(name, lambda value=value: M.RefractoryOperator(operator.budget, cf_depth=value))
    used = operator.budget.counts["interval_terms"]-before
    return {"rows": rows, "new_interval_terms": used,
            "passed": all(row["rejected"] for row in rows) and used == 0}


def run(source_commit, output):
    started = time.perf_counter()
    budget = M.Budget()
    operator = M.RefractoryOperator(budget)
    names = ("model.py", "qualify.py", "THEOREM_ZH.md", "PROTOCOL_ZH.md")
    hashes = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in names}
    hashes["../first_passage_reset_20261230_r2/model.py"] = hashlib.sha256(M.BASE_PATH.read_bytes()).hexdigest()
    result = {"schema": "hepta.hcsn.first-passage-refractory.v1",
              "execution_id": os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
              "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
              "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "source_commit": source_commit, "source_sha256": hashes, "box": M.BOX,
              "parameter_order": M.PARAMETERS, "labels": M.LABELS,
              "status": "running", "accepted": False, "panel": []}
    output.parent.mkdir(parents=True, exist_ok=True)

    def save():
        result["counts"] = dict(budget.counts)
        result["arithmetic_operations"] = dict(budget.operations)
        result["elapsed_seconds"] = time.perf_counter()-started
        output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")

    save()
    try:
        with mp.workdps(100):
            for index, parameters in enumerate(PANEL):
                numerical = operator.evaluate(parameters)
                expected = reference_derivatives(parameters, budget)
                comparison = compare(numerical, expected)
                result["panel"].append({"index": index, "interval": numerical, "reference": comparison})
                print(json.dumps({"stage": "six_parameter_panel", "index": index,
                                  "status": numerical["status"], "reference_passed": comparison["passed"]}), flush=True)
                save()

            center = operator.evaluate(SWITCH)
            center_ref = compare(center, reference_derivatives(SWITCH, budget))
            sides, distance_by_delta = [], {}
            for delta, times in (("1e-4", (".9999","1.0001")),
                                 ("1e-8", (".99999999","1.00000001"))):
                differences = []
                for final in times:
                    parameters = list(SWITCH)
                    parameters[-1] = final
                    numerical = operator.evaluate(parameters)
                    difference = max(abs(numerical["outputs"][name]-center["outputs"][name]) for name in M.LABELS)
                    differences.append(difference)
                    sides.append({"delta": delta, "interval": numerical, "maximum_output_difference": difference})
                distance_by_delta[delta] = max(differences)
            exact_counts = []
            for final in ("."+"9"*30, "1."+"0"*29+"1"):
                parameters = list(SWITCH)
                parameters[-1] = final
                exact_counts.append(operator.evaluate(parameters))
            result["cutoff_surface"] = {
                "center": center, "center_reference": center_ref, "sides": sides,
                "maximum_difference_by_delta": distance_by_delta,
                "continuity_passed": bool(distance_by_delta["1e-8"] <= 2e-5 and
                                         distance_by_delta["1e-8"] <= .01*distance_by_delta["1e-4"]+1e-12),
                "exact_decimal_sides": exact_counts,
                "exact_activation_passed": [row["active_terms"] for row in exact_counts] == [4,5],
                "all_interval_gates": all(row["interval"]["status"] == "accepted" for row in sides)
                                     and center["status"] == "accepted"
                                     and all(row["status"] == "accepted" for row in exact_counts)}
            save()
            result["unequal_gap_convolution"] = convolution(budget)
            save()

            scale_points = ((".6",".8","-.3",".8",".2","1.7"),
                            (".66",".88","-.33",".88",".2","1.7"))
            scaled = [operator.evaluate(point) for point in scale_points]
            scale_rows = {}
            for name in ("m","j"):
                left, right = [recorded_interval(row["enclosures"][name]) for row in scaled]
                overlap = bool(max(left.a, right.a) <= min(left.b, right.b))
                difference = abs(mp.mpf(scaled[0]["outputs"][name])-mp.mpf(scaled[1]["outputs"][name]))
                limit = sum(mp.mpf(row["absolute_error_upper"][name]) for row in scaled)
                euler = mp.iv.mpf(0)
                for coefficient, suffix in zip(scale_points[0][:4], ("x0","a","mu","sigma")):
                    euler += mp.iv.mpf(coefficient)*recorded_interval(scaled[0]["enclosures"][name+"_"+suffix])
                scale_rows[name] = {"overlap": overlap, "difference": mp.nstr(difference,30),
                                    "returned_error_sum": mp.nstr(limit,30), "euler_enclosure": str(euler),
                                    "passed": bool(overlap and difference <= limit and euler.a <= 0 <= euler.b)}
            result["spatial_scale"] = {"points": scaled, "channels": scale_rows,
                                      "passed": all(row["passed"] for row in scale_rows.values())
                                                and all(row["status"] == "accepted" for row in scaled)}
            baseline = result["panel"][0]["interval"]
            changed = list(PANEL[0])
            changed[4] = ".4"
            delayed = operator.evaluate(changed)
            coarse = M.RefractoryOperator(budget, cf_depth=1).evaluate(PANEL[1])
            wrong_derivative = baseline["outputs"]["m_x0"]+baseline["outputs"]["m_a"]
            result["negative_controls"] = {
                "tied_initial_reset_gap": {"correct_m_x0": baseline["outputs"]["m_x0"],
                    "wrong_m_x0": wrong_derivative,
                    "difference": abs(baseline["outputs"]["m_a"]),
                    "passed": abs(baseline["outputs"]["m_a"]) > 1e-3},
                "wrong_refractory": {"result": delayed,
                    "mean_difference": abs(delayed["outputs"]["m"]-baseline["outputs"]["m"]),
                    "passed": delayed["status"] == "accepted" and
                              abs(delayed["outputs"]["m"]-baseline["outputs"]["m"]) > 1e-3},
                "coarse_cdf": {"result": coarse, "passed": coarse["status"] == "precision_not_met"}}
            zero = operator.evaluate((".7",".9","-.2",".8",".4","0"))
            early = result["panel"][5]["interval"]
            result["zero_and_first_event"] = {
                "zero": zero, "early": early,
                "passed": all(v == 0 for v in zero["outputs"].values())
                          and zero["active_terms"] == 0 and early["active_terms"] == 1
                          and all(early["outputs"][k] == 0 for k in ("m_a","m_h","j_a","j_h"))}
            result["invalid_inputs"] = invalid_controls(operator)
            a, mu, sigma, age, future = map(mp.mpf, (".8","-.4",".8",".7",".3"))
            age_cdf = kernel(a,mu,sigma,age)[0]
            conditional = (kernel(a,mu,sigma,age+future)[0]-age_cdf)/(1-age_cdf)
            fresh = kernel(a,mu,sigma,future)[0]
            result["initial_age_control"] = {
                "age": ".7", "future_time": ".3", "conditional_residual_cdf": mp.nstr(conditional,80),
                "wrong_fresh_cdf": mp.nstr(fresh,80), "difference": mp.nstr(abs(conditional-fresh),30),
                "passed": bool(abs(conditional-fresh) > mp.mpf("1e-3"))}
            save()

            final_hashes = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in names}
            final_hashes["../first_passage_reset_20261230_r2/model.py"] = hashlib.sha256(M.BASE_PATH.read_bytes()).hexdigest()
            checks = {
                "six_point_precision_gates": all(row["interval"]["status"] == "accepted" for row in result["panel"]),
                "all_six_parameter_derivatives": all(row["reference"]["passed"] for row in result["panel"]),
                "cutoff_center_derivatives": center_ref["passed"] and result["cutoff_surface"]["all_interval_gates"],
                "cutoff_continuity": result["cutoff_surface"]["continuity_passed"],
                "exact_rational_activation": result["cutoff_surface"]["exact_activation_passed"],
                "independent_unequal_gap_convolution": result["unequal_gap_convolution"]["passed"],
                "spatial_scale_and_zero_direction": result["spatial_scale"]["passed"],
                "three_mechanism_precision_negative_controls": all(row["passed"] for row in result["negative_controls"].values()),
                "zero_time_and_first_event_separation": result["zero_and_first_event"]["passed"],
                "invalid_input_rejection_without_terms": result["invalid_inputs"]["passed"],
                "initial_age_limitation": result["initial_age_control"]["passed"],
                "source_bytes_unchanged": hashes == final_hashes,
                "bounded_work": all(budget.counts[name] <= value for name,value in budget.LIMITS.items())
                                and time.perf_counter()-started <= 120.,
            }
            result.update(checks=checks, accepted=all(checks.values()), status="completed",
                          environment={"python": platform.python_version(), "numpy": np.__version__,
                                       "mpmath": mp.__version__,
                                       "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                                       "omp_threads": os.environ.get("OMP_NUM_THREADS")},
                          budget={"count_limits": budget.LIMITS, "program_seconds": 120,
                                  "external_supervisor_seconds": 180})
    except Exception as error:
        result.update(status="failed", accepted=False,
                      failure={"type": type(error).__name__, "message": str(error)})
    save()
    print(json.dumps({"status": result["status"], "accepted": result["accepted"],
                      "checks": result.get("checks", {}), "counts": result["counts"],
                      "elapsed_seconds": result["elapsed_seconds"]}), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, default=HERE/"RESULTS.json")
    args = parser.parse_args()
    result = run(args.source_commit, args.output)
    raise SystemExit(0 if result["accepted"] else 2)
