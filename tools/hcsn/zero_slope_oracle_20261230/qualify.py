"""One frozen numerical cross-check of continuous zero-slope formulas."""

import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time

BOOT_WALL, BOOT_CPU = time.perf_counter(), time.process_time()

import mpmath as mp
import numpy as np
import scipy

from . import oracle

HERE = Path(__file__).resolve().parent
P = json.loads((HERE/"PROTOCOL.json").read_text())
PREVIOUS_RELATIVE = Path("research/hcsn_free_boundary_flow_20261230/cloud/colab_nonautonomous/nonautonomous.json.gz")
OUTPUTS = ("M", "JT", "F1")
FAMILIES = (("neutral", 0.0), ("constant_negative", -0.25))
POINTS = ((0.0, 0.125), (0.0, 1.0), (0.5, 0.5), (1.0, 1.0))
REJECTS = (
    ("evaluate_bool", "evaluate", (True,)),
    ("evaluate_integer", "evaluate", (0,)),
    ("evaluate_unsupported", "evaluate", (0.125,)),
    ("evaluate_nan", "evaluate", (float("nan"),)),
    ("evaluate_infinity", "evaluate", (float("inf"),)),
    ("point_negative_release", "volterra_point", (0.0, -0.25, 0.5)),
    ("point_zero_duration", "volterra_point", (0.0, 0.0, 0.0)),
    ("point_past_horizon", "volterra_point", (0.0, 1.5, 1.0)),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(value):
    if isinstance(value, mp.mpf):
        return {"decimal": mp.nstr(value, 85), "rounded_binary64": safe(float(value))}
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": "nan" if math.isnan(value) else ("+inf" if value > 0 else "-inf")}
    if isinstance(value, dict):
        return {key: safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(item) for item in value]
    return value


def difference_mp(value, reference):
    observed = mp.mpf(float(value))
    if not mp.isfinite(observed) or not mp.isfinite(reference):
        return {"finite": False, "scaled_error": float("inf")}
    absolute = abs(observed-reference)
    scale = max(mp.mpf(1), abs(observed), abs(reference))
    return {"finite": True, "observed": float(value),
            "reference_decimal": mp.nstr(reference, 85), "reference_rounded_binary64": float(reference),
            "absolute_error": float(absolute), "scale": float(scale), "scaled_error": float(absolute/scale)}


def _mp_density(y, a, u):
    if not u:
        return mp.mpf(0)
    sigma = mp.mpf(3)/4
    return y*mp.exp(-(y+a*u)**2/(2*sigma*sigma*u))/(sigma*mp.sqrt(2*mp.pi*u**3))


def _mp_tail(y, a, u):
    if not u:
        return mp.mpf(0)
    sigma, horizon = mp.mpf(3)/4, mp.mpf(2)
    return y*mp.exp(-a*y/sigma**2-a*a*u/(2*sigma**2))*mp.erfc(y/(sigma*mp.sqrt(2*u)))/(4*horizon*sigma**2)


def _mp_event(a, n, u):
    if not u:
        return mp.mpf(0)
    y, calendar, sigma = mp.mpf(n)/2, u+mp.mpf(n-1)/4, mp.mpf(3)/4
    return -calendar*(y+a*u)*_mp_density(y, a, u)/(4*sigma**2)-_mp_tail(y, a, u)


def _mp_integrate(function, upper, label, counts, trace):
    before = counts["mp_integrand_calls"]
    record = {"label": label, "upper_decimal": mp.nstr(upper, 85)}
    trace.append(record)
    wall, cpu = time.perf_counter(), time.process_time()

    def integrand(v):
        counts["mp_integrand_calls"] += 1
        return function(v)

    try:
        counts["mp_quad_attempts"] += 1
        value, error = mp.quad(integrand, [0, upper/4, upper/2, 3*upper/4, upper],
                               method="tanh-sinh", error=True, maxdegree=P["mpmath"]["maxdegree"])
        counts["mp_quad_completed"] += 1
        record.update(status="completed", value_decimal=mp.nstr(value, 85),
                      estimated_error_decimal=mp.nstr(error, 85))
        return value
    except Exception as exc:
        record.update(status="exception", exception={"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        record["integrand_calls"] = counts["mp_integrand_calls"]-before
        record["cost"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}


def mp_evaluate(a, counts, trace):
    counts["mp_evaluate_attempts"] += 1
    a = mp.mpf(a)
    terms = []
    for n in range(1, 9):
        upper = mp.mpf(2)-mp.mpf(n-1)/4
        terminal = _mp_event(a, n, upper)
        cumulative = _mp_integrate(lambda u, n=n: _mp_event(a, n, u), upper,
                                   "event_"+str(n), counts, trace)
        terms.append({"n": n, "terminal_density_b": terminal, "cumulative_probability_b": cumulative})
    values = {"M": mp.fsum(row["cumulative_probability_b"] for row in terms),
              "JT": mp.fsum(row["terminal_density_b"] for row in terms),
              "F1": terms[0]["cumulative_probability_b"]}
    counts["mp_evaluate_completed"] += 1
    return {"terms": terms, "values": values, "quadrature_trace": trace}


def mp_point(a, s, u, counts):
    counts["mp_point_attempts"] += 1
    a, s, u = mp.mpf(a), mp.mpf(s), mp.mpf(u)
    x, sigma = mp.mpf(1)/2, mp.mpf(3)/4
    value = -(2*s+u)*(x+a*u)*_mp_density(x, a, u)/(4*sigma**2)-_mp_tail(x, a, u)
    counts["mp_point_completed"] += 1
    return value


def scipy_trace_ok(trace, expected):
    return len(trace) == expected and all(row["status"] == "completed" and not row["warnings"] and not row["messages"]
        and math.isfinite(row["value"]) and 0 <= row["estimated_absolute_error"] <= P["scipy_quad"]["estimate_gate"]
        for row in trace)


def mp_trace_ok(trace):
    return len(trace) == 8 and all(row["status"] == "completed"
        and mp.isfinite(mp.mpf(row["value_decimal"]))
        and 0 <= mp.mpf(row["estimated_error_decimal"]) <= mp.mpf(P["mpmath"]["estimate_gate"])
        for row in trace)


def run_family(family, a, row, check, core_counts, counts):
    row.update(family=family, a=a, scipy_trace=[], mpmath_trace=[], phase_cost={})
    wall, cpu = time.perf_counter(), time.process_time()
    observed = oracle.evaluate(a, counters=core_counts, trace=row["scipy_trace"])
    row["phase_cost"]["scipy_oracle"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}
    row["scipy"] = observed
    wall, cpu = time.perf_counter(), time.process_time()
    expected = mp_evaluate(a, counts, row["mpmath_trace"])
    row["phase_cost"]["mpmath_numeric_cross"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}
    row["mpmath"] = expected
    check("result_layout", [v["n"] for v in observed["terms"]] == [v["n"] for v in expected["terms"]] == list(range(1, 9))
          and all(v["active_upper"] == 2.0-(v["n"]-1)*0.25 for v in observed["terms"])
          and observed["values"]["F1"] == observed["terms"][0]["cumulative_probability_b"]
          and expected["values"]["F1"] == expected["terms"][0]["cumulative_probability_b"], family)
    check("all_readouts_and_terms_finite", all(math.isfinite(v) for v in observed["values"].values())
          and all(mp.isfinite(v) for v in expected["values"].values())
          and all(math.isfinite(v[field]) for v in observed["terms"] for field in ("terminal_density_b", "cumulative_probability_b"))
          and all(mp.isfinite(v[field]) for v in expected["terms"] for field in ("terminal_density_b", "cumulative_probability_b")), family)
    check("scipy_quad_return_and_estimate", scipy_trace_ok(row["scipy_trace"], 8), family)
    check("mp_quad_return_and_estimate", mp_trace_ok(row["mpmath_trace"]), family)
    check("quadrature_callback_counts_match", all(v["integrand_calls"] == v["reported_neval"] for v in row["scipy_trace"])
          and all(v["integrand_calls"] > 0 for v in row["mpmath_trace"]), family)
    compared = row["readout_comparisons"] = {}
    for key in OUTPUTS:
        compared[key] = difference_mp(observed["values"][key], expected["values"][key])
        check(key+"_readout_numeric_cross", compared[key]["scaled_error"] <= P["numeric_cross_scaled_tolerance"], family)
    row["term_comparisons"] = []
    for actual, reference in zip(observed["terms"], expected["terms"]):
        n = actual["n"]
        item = {"n": n}
        for key, field in (("M", "cumulative_probability_b"), ("JT", "terminal_density_b")):
            item[key] = difference_mp(actual[field], reference[field])
            check(key+"_term_"+str(n)+"_numeric_cross", item[key]["scaled_error"] <= P["numeric_cross_scaled_tolerance"], family)
        row["term_comparisons"].append(item)
    return expected


def run_point(family, a, s, u, row, check, core_counts, counts):
    label = family+"/s="+str(s)+"/u="+str(u)
    row.update(label=label, family=family, a=a, s=s, u=u, scipy_trace=[])
    actual = oracle.volterra_point(a, s, u, counters=core_counts, trace=row["scipy_trace"])
    row["scipy"] = actual
    expected = mp_point(a, s, u, counts)
    row["mpmath_closed"] = expected
    check("point_layout", actual["s"] == s and actual["u"] == u and actual["t"] == s+u, label)
    check("point_values_finite", all(math.isfinite(actual[k]) for k in ("source_b", "convolution_b", "volterra_sum", "closed"))
          and mp.isfinite(expected), label)
    check("point_scipy_quad_success", scipy_trace_ok(row["scipy_trace"], 1), label)
    check("point_scipy_callback_count", row["scipy_trace"][0]["integrand_calls"] == row["scipy_trace"][0]["reported_neval"], label)
    comparisons = row["comparisons"] = {
        "volterra_closed": difference_mp(actual["volterra_sum"], mp.mpf(actual["closed"])),
        "volterra_mp": difference_mp(actual["volterra_sum"], expected),
        "closed_mp": difference_mp(actual["closed"], expected)}
    for key, compared in comparisons.items():
        check(key+"_numeric_cross", compared["scaled_error"] <= P["numeric_cross_scaled_tolerance"], label)


def grid_diagnostics(previous, targets):
    by_name, result = {r["name"]: r for r in previous["cases"]}, []
    for family, _ in FAMILIES:
        if family not in targets:
            result.append({"family": family, "status": "continuous_target_unavailable"})
            continue
        item = {"family": family, "N": [32, 64, 128, 256], "readouts": {},
                "scope": "Saved b gradients against a new continuous numerical oracle; diagnostics, no pass/fail error gate."}
        for key in OUTPUTS:
            comparisons = []
            for N in item["N"]:
                source = by_name[family+"_N"+str(N)]["gradients"][key]
                comparisons.append({"N": N, "torch_b": source["torch"][3], "analytic_discrete_b": source["reference"][3],
                    "torch_vs_continuous": difference_mp(source["torch"][3], targets[family]["values"][key]),
                    "analytic_discrete_vs_continuous": difference_mp(source["reference"][3], targets[family]["values"][key])})
            errors = [r["torch_vs_continuous"]["absolute_error"] for r in comparisons]
            orders = [{"value": math.log2(a)-math.log2(b), "reason": "diagnostic only"} if a > 0 and b > 0 and math.isfinite(a+b)
                      else {"value": None, "reason": "zero or nonfinite error"} for a, b in zip(errors[:-1], errors[1:])]
            item["readouts"][key] = {"comparisons": comparisons, "continuous_observed_orders": orders}
        result.append(item)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("result output exists; provide a new path")
    source_paths = {name: HERE/name for name in ("oracle.py", "qualify.py", "README.md", "PROTOCOL.json")}
    sources = {name: path.read_bytes() for name, path in source_paths.items()}
    previous_path = HERE.parents[2]/PREVIOUS_RELATIVE
    carrier = previous_path.read_bytes()
    original = gzip.decompress(carrier)
    previous = json.loads(original)
    core_counts = oracle.new_counters()
    counts = {prefix+suffix: 0 for prefix in ("mp_evaluate", "mp_quad", "mp_point")
              for suffix in ("_attempts", "_completed")}
    counts.update(mp_integrand_calls=0, old_grid_forward_calls=0, backward_calls=0,
                  finite_difference_calls=0, fit_calls=0)
    records, families, points, refused, targets = [], [], [], [], {}
    diagnostics, diagnostics_error, active_dps = [], None, None

    def check(name, passed, detail=""):
        records.append({"name": name, "passed": bool(passed), "detail": detail})

    def snapshot():
        return {"oracle": dict(core_counts), "qualification": dict(counts)}

    def delta(before):
        return {group: {key: value-before[group][key] for key, value in current.items()}
                for group, current in (("oracle", core_counts), ("qualification", counts))}

    try:
        source_ok = (set(P["source_sha256"]) == set(sources)-{"PROTOCOL.json"}
                     and all(sha(sources[name]) == digest for name, digest in P["source_sha256"].items()))
        contract = (P["families"] == [{"family": family, "a": a} for family, a in FAMILIES]
            and P["points"] == [list(v) for v in POINTS]
            and P["rejection_names"] == [r[0] for r in REJECTS]
            and (oracle.X, oracle.SIGMA, oracle.T, oracle.REFRACTORY, oracle.ACTIVE_TERMS) == (0.5, 0.75, 2.0, 0.25, 8)
            and oracle.QUAD_EPSABS == P["scipy_quad"]["epsabs"] == 1e-12
            and oracle.QUAD_EPSREL == P["scipy_quad"]["epsrel"] == 1e-12
            and oracle.QUAD_LIMIT == P["scipy_quad"]["limit"] == 256
            and P["scipy_quad"]["estimate_gate"] == 5e-12
            and P["mpmath"]["dps"] == 80 and P["mpmath"]["maxdegree"] == 10
            and P["mpmath"]["estimate_gate"] == "1e-45"
            and P["numeric_cross_scaled_tolerance"] == 2e-11
            and P["previous_result"]["repo_relative_path"] == str(PREVIOUS_RELATIVE))
        old = P["previous_result"]
        carrier_ok = sha(carrier) == old["gzip_sha256"] and len(carrier) == old["gzip_bytes"]
        original_ok = sha(original) == old["original_sha256"] and len(original) == old["original_bytes"]
        selected = {row["name"]: row for row in previous["cases"]}
        scope_ok = previous["checks"] == 779 and previous["all_passed"] is True and not previous["failures"]
        scope_ok = scope_ok and previous["source_sha256"]["PROTOCOL.json"] == old["protocol_sha256"]
        for family, a in FAMILIES:
            for N in (32, 64, 128, 256):
                row = selected[family+"_N"+str(N)]
                scope_ok = scope_ok and row["parameters"] == [0.5, 0.75, a, 0.0] and row["N"] == N
                scope_ok = scope_ok and all(row["gradients"][key]["parameter_order"] == ["x", "sigma", "a", "b"]
                                            for key in OUTPUTS)
        for name, passed in (("frozen_source_identity", source_ok), ("protocol_frozen", P["frozen"] is True),
            ("protocol_contract", contract), ("previous_carrier_identity", carrier_ok),
            ("previous_raw_identity", original_ok), ("previous_result_scope", scope_ok)):
            check(name, passed)
        if not all((source_ok, P["frozen"] is True, contract, carrier_ok, original_ok, scope_ok)):
            raise ValueError("source, protocol or previous-result binding failed before numerical evaluation")
        with mp.workdps(P["mpmath"]["dps"]):
            active_dps = mp.mp.dps
            for family, a in FAMILIES:
                row = {"family": family, "a": a}
                families.append(row)
                before, wall, cpu, first = snapshot(), time.perf_counter(), time.process_time(), len(records)
                try:
                    targets[family] = run_family(family, a, row, check, core_counts, counts)
                    check("family_execution_completed", True, family)
                    row["status"] = "completed"
                except Exception as exc:
                    check("family_execution_completed", False, family)
                    row.update(status="exception", exception={"type": type(exc).__name__, "message": str(exc)})
                row["checks_passed"] = all(r["passed"] for r in records[first:])
                row["entry_count_deltas"] = delta(before)
                row["cost"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}
            for family, a in FAMILIES:
                for s, u in POINTS:
                    label = family+"/s="+str(s)+"/u="+str(u)
                    row = {"label": label}
                    points.append(row)
                    before, wall, cpu, first = snapshot(), time.perf_counter(), time.process_time(), len(records)
                    try:
                        run_point(family, a, s, u, row, check, core_counts, counts)
                        check("point_execution_completed", True, label)
                        row["status"] = "completed"
                    except Exception as exc:
                        check("point_execution_completed", False, label)
                        row.update(status="exception", exception={"type": type(exc).__name__, "message": str(exc)})
                    row["checks_passed"] = all(r["passed"] for r in records[first:])
                    row["entry_count_deltas"] = delta(before)
                    row["cost"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}
            try:
                diagnostics = grid_diagnostics(previous, targets)
            except Exception as exc:
                diagnostics_error = {"type": type(exc).__name__, "message": str(exc)}
                check("saved_grid_diagnostics_completed", False, str(diagnostics_error))
        for name, method, arguments in REJECTS:
            before = snapshot()
            error, recognized = None, False
            try:
                getattr(oracle, method)(*arguments, counters=core_counts)
            except Exception as exc:
                recognized = isinstance(exc, (TypeError, ValueError))
                error = {"type": type(exc).__name__, "message": str(exc)}
            difference = delta(before)
            expected_key = method+"_attempts"
            passed = recognized and difference["oracle"].get(expected_key) == 1
            passed = passed and all(v == (1 if k == expected_key else 0) for k, v in difference["oracle"].items())
            passed = passed and not any(difference["qualification"].values())
            check("rejected_before_scientific_work", passed, name)
            refused.append({"name": name, "method": method, "arguments": arguments, "passed": passed,
                            "exception": error, "entry_count_deltas": difference})
    except Exception as exc:
        check("qualification_execution_completed", False, type(exc).__name__+": "+str(exc))
    actual_counts = snapshot()
    for group, expected in P["expected_execution_counts"].items():
        for name, value in expected.items():
            check("actual_entry_count", actual_counts[group].get(name) == value, group+"."+name)
    scipy_traces = [part for row in families+points for part in row.get("scipy_trace", [])]
    mp_traces = [part for row in families for part in row.get("mpmath_trace", [])]
    check("all_scipy_callbacks_reconciled", sum(t["integrand_calls"] for t in scipy_traces) == core_counts["scipy_integrand_calls"])
    check("all_mpmath_callbacks_reconciled", sum(t["integrand_calls"] for t in mp_traces) == counts["mp_integrand_calls"])
    check("no_torch_import", "torch" not in sys.modules)
    check("source_bytes_unchanged", all(path.read_bytes() == sources[name] for name, path in source_paths.items()))
    check("previous_carrier_unchanged", previous_path.read_bytes() == carrier)
    check("unique_check_identity", len({(row["name"], row["detail"]) for row in records}) == len(records))
    check("declared_check_count", len(records)+1 == P["expected_total_checks"])
    failures = [row for row in records if not row["passed"]]
    result = {"schema": "hepta.hcsn.zero-slope-oracle-result.v1", "checks": len(records), "all_passed": not failures,
        "check_records": records, "failures": failures, "families": families, "volterra_points": points,
        "rejections": refused, "saved_grid_diagnostics": diagnostics, "saved_grid_diagnostics_error": diagnostics_error,
        "execution_counts": actual_counts, "protocol": P,
        "source_sha256": {name: sha(data) for name, data in sources.items()},
        "previous_result": {"carrier_bytes": len(carrier), "carrier_sha256": sha(carrier),
                            "original_bytes": len(original), "original_sha256": sha(original)},
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
            "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mp.__version__,
            "device": "cpu", "scipy_dtype": "float64", "mpmath_working_dps_observed": active_dps,
            "torch_imported": "torch" in sys.modules,
            "thread_environment": {key: os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
        "cost": {"wall_seconds_before_result_write": time.perf_counter()-BOOT_WALL,
            "cpu_seconds_before_result_write": time.process_time()-BOOT_CPU,
            "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "phase_family_point_and_process_times_are_nested": True},
        "scope": P["scope"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(safe(result), handle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        handle.write("\n")
    print(json.dumps({"all_passed": not failures, "checks": len(records), "failures": len(failures),
                      "execution_counts": actual_counts, "cost": result["cost"]}, allow_nan=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
