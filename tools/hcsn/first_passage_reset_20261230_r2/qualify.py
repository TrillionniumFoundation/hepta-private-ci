"""Frozen finite first-passage/reset panel and independent renewal checks."""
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
import scipy
from scipy.special import ndtr

import model as M

HERE = Path(__file__).resolve().parent
PANEL = [("1", mu, ".8", t) for mu in ("-.4", "0", ".4") for t in (".2", "1", "3")]
PANEL += [(".75", "-.6", ".6", "3"), (".75", ".6", "1", ".2"),
          ("1.25", "-.6", "1", ".2"), ("1.25", ".6", ".6", "3")]


def scalar_kernel(x, mu, sigma, t, density_only=False):
    if not t:
        return mp.mpf(0) if density_only else (mp.mpf(0), mp.mpf(0))
    plus, minus = (x + mu*t)/(sigma*mp.sqrt(t)), (x-mu*t)/(sigma*mp.sqrt(t))
    f = x*mp.exp(-plus*plus/2)/(sigma*mp.sqrt(2*mp.pi)*t**mp.mpf("1.5"))
    if density_only:
        return f
    value = (mp.erfc(plus/mp.sqrt(2)) + mp.exp(-2*mu*x/sigma**2)*mp.erfc(minus/mp.sqrt(2)))/2
    return value, f


def scalar_reference(values, count, budget):
    x, mu, sigma, t = values
    mean, current = mp.mpf(0), mp.mpf(0)
    for n in range(1, count+1):
        budget.tick("reference_terms")
        first, density = scalar_kernel(n*x, mu, sigma, t)
        mean += first
        current += density
    return mean, current


def reference_with_derivatives(values, count, budget):
    values = tuple(mp.mpf(v) for v in values)
    base = scalar_reference(values, count, budget)
    derivatives = [[None]*4 for _ in range(2)]
    for column in range(4):
        for row in range(2):
            def changed(value):
                other = list(values); other[column] = value
                return scalar_reference(other, count, budget)[row]
            derivatives[row][column] = mp.diff(changed, values[column])
    return dict(zip(M.LABELS, base + tuple(derivatives[0]) + tuple(derivatives[1])))


def interval_endpoints(text):
    lower, upper = text[1:-1].split(",")
    return mp.mpf(lower), mp.mpf(upper)


def compare_reference(result, reference):
    rows = {}
    for name in M.LABELS:
        lower, upper = interval_endpoints(result["enclosures"][name])
        value = reference[name]
        error = abs(mp.mpf(result["outputs"][name])-value)
        rows[name] = {"reference": mp.nstr(value, 80), "inside_recorded_enclosure": bool(lower <= value <= upper),
                      "returned_error": mp.nstr(error, 30),
                      "within_reported_error": bool(error <= mp.mpf(result["absolute_error_upper"][name]))}
    return {"components": rows, "passed": all(v["inside_recorded_enclosure"] and v["within_reported_error"] for v in rows.values())}


def grid_renewal(mu, size, budget):
    budget.tick("grid_runs")
    started = time.perf_counter()
    x, sigma, final = 1., .8, 3.
    step = final/size
    positive = np.arange(1, size+1, dtype=float)*step
    plus = (x+mu*positive)/(sigma*np.sqrt(positive))
    minus = (x-mu*positive)/(sigma*np.sqrt(positive))
    f = np.r_[0., x*np.exp(-plus*plus/2)/(sigma*np.sqrt(2*np.pi)*positive**1.5)]
    single = np.r_[0., ndtr(-plus)+np.exp(-2*mu*x/sigma**2)*ndtr(-minus)]
    mean, current = np.zeros(size+1), np.zeros(size+1)
    for i in range(1, size+1):
        if i % 128 == 0:
            budget.check()
        current[i] = f[i]+step*np.dot(f[1:i], current[i-1:0:-1])
        mean[i] = single[i]+step*np.dot(f[1:i], mean[i-1:0:-1])
    return {"mu": mu, "grid_size": size, "endpoint": [float(mean[-1]), float(current[-1])],
            "kernel_density_nodes": size, "normal_cdf_calls": 2*size,
            "dot_products": 2*size, "scalar_multiplication_terms": size*(size-1),
            "seconds": time.perf_counter()-started}


def convolution_checks(budget):
    rows = []
    for drift in ("-.4", "0", ".4"):
        by_precision = []
        for digits in (40, 60):
            with mp.workdps(digits):
                x, mu, sigma, t = map(mp.mpf, ("1", drift, ".8", "1.5"))
                before = budget.counts["quadrature_nodes"]
                started = time.perf_counter()
                results = []
                for density_target in (False, True):
                    def integrand(s):
                        budget.tick("quadrature_nodes")
                        left = scalar_kernel(x, mu, sigma, s, density_only=True)
                        right = scalar_kernel(x, mu, sigma, t-s, density_only=density_target)
                        return left*(right if density_target else right[0])
                    value, estimate = mp.quad(integrand, [0, t/4, t/2, 3*t/4, t], error=True)
                    results.append((value, estimate))
                expected = scalar_kernel(2*x, mu, sigma, t)
                differences = [abs(v[0]-e) for v, e in zip(results, expected)]
                by_precision.append({"digits": digits, "values": [mp.nstr(v[0], digits) for v in results],
                    "quadrature_error_estimates_not_bounds": [mp.nstr(v[1], 12) for v in results],
                    "closed_form_differences": [mp.nstr(v, 20) for v in differences],
                    "nodes": budget.counts["quadrature_nodes"]-before,
                    "seconds": time.perf_counter()-started})
        with mp.workdps(100):
            stability = [abs(mp.mpf(a)-mp.mpf(b)) for a,b in zip(by_precision[0]["values"], by_precision[1]["values"])]
            passed = all(mp.mpf(v) <= mp.mpf("1e-30") for level in by_precision for v in level["closed_form_differences"])
            passed = passed and max(stability) <= mp.mpf("1e-30")
            rows.append({"mu": drift, "precisions": by_precision,
                         "precision_change": [mp.nstr(v, 20) for v in stability], "passed": bool(passed)})
    return rows


def invalid_controls(operator):
    ordinary = np.array([1., -.4, .8, 1.])
    probes = [
        ("complex_nonzero", ordinary.astype(complex)+1j),
        ("complex_zero_imaginary", ordinary.astype(np.complex64)),
        ("nan", [1, np.nan, .8, 1]), ("infinity", [1, -.4, np.inf, 1]),
        ("boolean", [True, -.4, .8, 1]), ("wrong_shape", ordinary.reshape(1,4)),
        ("short", ordinary[:3]), ("zero_reset", [0, -.4, .8, 1]),
        ("negative_reset", [-1, -.4, .8, 1]), ("zero_diffusion", [1, -.4, 0, 1]),
        ("negative_diffusion", [1, -.4, -1, 1]), ("negative_time", [1, -.4, .8, -1]),
        ("unproved_early_time", [1, -.4, .8, .1]), ("unproved_late_time", [1, -.4, .8, 4]),
        ("outside_drift", [1, .7, .8, 1]),
    ]
    before = operator.budget.counts["interval_terms"]
    rows = []
    for name, values in probes:
        try:
            operator.evaluate(values)
        except ValueError as error:
            rows.append({"name": name, "rejected": True, "exception": str(error)})
        except Exception as error:
            rows.append({"name": name, "rejected": False, "exception": type(error).__name__+": "+str(error)})
        else:
            rows.append({"name": name, "rejected": False})
    for name, kwargs in (("complex_tolerance", {"tolerance": 1e-12+1j}),
                          ("nonpositive_tolerance", {"tolerance": 0}),
                          ("noninteger_cutoff", {"cutoff": 4.5})):
        try:
            operator.evaluate(ordinary, **kwargs)
        except ValueError as error:
            rows.append({"name": name, "rejected": True, "exception": str(error)})
        except Exception as error:
            rows.append({"name": name, "rejected": False, "exception": type(error).__name__+": "+str(error)})
        else:
            rows.append({"name": name, "rejected": False})
    return {"rows": rows, "new_interval_terms": operator.budget.counts["interval_terms"]-before,
            "passed": all(row["rejected"] for row in rows) and operator.budget.counts["interval_terms"] == before}


def run(source_commit, output):
    started = time.perf_counter()
    budget = M.Budget()
    operator = M.RenewalOperator(budget)
    paths = ("model.py", "qualify.py", "THEOREM_ZH.md", "PROTOCOL_ZH.md", "PUBLIC_SOURCES.md")
    hashes = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in paths}
    result = {"schema": "hepta.hcsn.first-passage-reset-renewal.v1",
              "execution_id": os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
              "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
              "started_at_utc": datetime.now(timezone.utc).isoformat(),
              "source_commit": source_commit, "source_sha256": hashes, "box": M.BOX,
              "labels": M.LABELS, "status": "running", "accepted": False, "panel": []}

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
                reference = reference_with_derivatives(parameters, numerical["cutoff"]+16, budget)
                comparison = compare_reference(numerical, reference)
                result["panel"].append({"index": index, "interval": numerical, "reference": comparison})
                print(json.dumps({"stage": "interval_panel", "index": index, "status": numerical["status"],
                                  "cutoff": numerical["cutoff"], "reference_passed": comparison["passed"]}), flush=True)
                save()

            grids = []
            for drift in ("-.4", "0", ".4"):
                reference = scalar_reference(tuple(map(mp.mpf, ("1", drift, ".8", "3"))), 56, budget)
                levels = [grid_renewal(float(drift), size, budget) for size in (512,1024,2048)]
                for level in levels:
                    errors = [abs(mp.mpf(v)-ref) for v,ref in zip(level["endpoint"], reference)]
                    level["maximum_error"] = float(max(errors))
                decreasing = all(levels[k+1]["maximum_error"] <= .6*levels[k]["maximum_error"]+1e-13 for k in (0,1))
                grids.append({"mu": drift, "levels": levels, "refinement_passed": decreasing,
                              "finest_error_passed": levels[-1]["maximum_error"] <= 2e-6})
            result["independent_volterra_grids"] = grids
            save()

            result["high_precision_convolution"] = convolution_checks(budget)
            save()

            negative = {}
            control = (".75","-.6","1","3")
            full = operator.evaluate(control)
            single = scalar_kernel(*map(mp.mpf, control))
            negative["first_passage_only"] = {"parameters": control,
                "full_outputs": full["outputs"], "single_outputs": [mp.nstr(v,40) for v in single],
                "count_difference": float(mp.mpf(full["outputs"]["m"])-single[0]),
                "operator_status": full["status"],
                "passed": bool(full["status"] == "accepted" and mp.mpf(full["outputs"]["m"])-single[0] > mp.mpf("1e-3"))}
            coarse = operator.evaluate(control, cutoff=4)
            negative["short_series"] = {"result": coarse, "passed": coarse["status"] == "precision_not_met"}
            inaccurate = M.RenewalOperator(budget, cf_depth=1).evaluate(("1","0",".8","1"))
            negative["coarse_cdf"] = {"result": inaccurate, "passed": inaccurate["status"] == "precision_not_met"}
            outward = operator.evaluate(("1",".4",".8","3"))
            conditioned = operator.evaluate(("1","-.4",".8","3"))
            probability = mp.exp(-2*mp.mpf(".4")/mp.mpf(".8")**2)
            difference = conditioned["outputs"]["m"]-outward["outputs"]["m"]
            negative["improper_defect_normalization"] = {
                "eventual_hit_probability": mp.nstr(probability,50),
                "correct_total_expected_count": mp.nstr(probability/(1-probability),50),
                "finite_outward_count": outward["outputs"]["m"],
                "wrong_conditioned_count": conditioned["outputs"]["m"],
                "count_difference": difference,
                "operator_statuses": [outward["status"], conditioned["status"]],
                "passed": outward["status"] == conditioned["status"] == "accepted" and difference > 1e-3}
            result["negative_controls"] = negative
            result["input_controls"] = invalid_controls(operator)
            zero = operator.evaluate(("1","0",".8","0"))
            result["zero_time"] = {"result": zero, "passed": all(v == 0 for v in zero["outputs"].values())}
            save()

            physical_t, k = mp.mpf(1), mp.mpf(".1")
            clock = operator.evaluate(("1","-.4",".8","1.1"))
            speed = 1+2*k*physical_t
            computed = [physical_t**2*clock["outputs"]["j"],
                        2*physical_t*clock["outputs"]["j"]+speed*physical_t**2*clock["outputs"]["j_t"]]
            reference_clock = []
            for channel in (0,1):
                def value(coefficient):
                    operational = physical_t+coefficient*physical_t**2
                    pair = scalar_reference((mp.mpf(1),mp.mpf("-.4"),mp.mpf(".8"),operational),56,budget)
                    return pair[0] if channel == 0 else (1+2*coefficient*physical_t)*pair[1]
                reference_clock.append(mp.diff(value,k))
            differences = [abs(a-b) for a,b in zip(computed, reference_clock)]
            result["deterministic_global_clock"] = {
                "physical_time": "1", "coefficient": ".1", "operational_time": "1.1",
                "clock_speed": "1.2", "operator_status": clock["status"],
                "analytic_chain_derivatives": [mp.nstr(v,40) for v in computed],
                "independent_derivatives": [mp.nstr(v,40) for v in reference_clock],
                "absolute_differences": [mp.nstr(v,20) for v in differences],
                "scope": "Deterministic global clock only; not state feedback or a clock restarted after each reset.",
                "passed": bool(clock["status"] == "accepted" and max(differences) <= mp.mpf("1e-12"))}
            final_hashes = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in paths}
            checks = {
                "uniform_error_gate_all_thirteen_points": all(row["interval"]["status"] == "accepted" for row in result["panel"]),
                "independent_values_and_all_first_derivatives": all(row["reference"]["passed"] for row in result["panel"]),
                "independent_volterra_refinement": all(row["refinement_passed"] and row["finest_error_passed"] for row in grids),
                "high_precision_two_cycle_convolution": all(row["passed"] for row in result["high_precision_convolution"]),
                "all_four_mechanism_and_precision_negative_controls": all(row["passed"] for row in negative.values()),
                "invalid_input_rejection_without_terms": result["input_controls"]["passed"],
                "exact_zero_time_extension": result["zero_time"]["passed"],
                "deterministic_global_clock_chain_rule": result["deterministic_global_clock"]["passed"],
                "source_bytes_unchanged": final_hashes == hashes,
                "bounded_calls_and_runtime": all(budget.counts[k] <= v for k,v in budget.LIMITS.items()) and time.perf_counter()-started <= 180.,
            }
            result.update(checks=checks, accepted=all(checks.values()), status="completed",
                          environment={"python": platform.python_version(), "numpy": np.__version__,
                                       "scipy": scipy.__version__, "mpmath": mp.__version__,
                                       "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                                       "omp_threads": os.environ.get("OMP_NUM_THREADS")},
                          budget={"count_limits": budget.LIMITS, "program_seconds": 180, "external_seconds": 240},
                          interpretation="Fixed-coefficient true discrete reset, differentiable population expectation. No pathwise smoothing, arbitrary time-varying coupling, or mechanical theta-limit claim.")
            save()
    except Exception as error:
        result.update(status="failed", error=type(error).__name__+": "+str(error))
        save()
        raise
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        raise ValueError("A full source commit is required")
    if args.output.exists():
        raise ValueError("Refuse overwriting an existing result")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = run(args.source_commit, args.output)
    print(json.dumps({k: result[k] for k in ("execution_id","status","accepted","checks","counts","elapsed_seconds")}), flush=True)
    raise SystemExit(0 if result["accepted"] else 1)
