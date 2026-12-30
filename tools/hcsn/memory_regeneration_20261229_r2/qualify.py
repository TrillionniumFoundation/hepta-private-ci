"""Independent waiting-time integrals and finite-memory rate diagnostics."""
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import mpmath as mp
import numpy as np

from bounds import compile_bound, normalized_distance_bound

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def direct_waiting_moment(amplitudes, rates, eta):
    """Integrate the first envelope arrival law using z=exp(-lambda_min*t)."""
    if not any(amplitudes):
        return mp.mpf(0)
    smallest = min(rates)
    def integrand(z):
        if z == 0:
            return mp.mpf(0)
        hazard = mp.fsum(a*z**(r/smallest) for a, r in zip(amplitudes, rates))
        cumulative = mp.fsum(a/r*(1-z**(r/smallest)) for a, r in zip(amplitudes, rates))
        return hazard*mp.exp(-cumulative)*z**(-eta/smallest)/(smallest*z)
    return mp.quad(integrand, [0, mp.mpf('1e-8'), mp.mpf('.001'), mp.mpf('.1'), mp.mpf('.5'), 1])


def run(protocol, records, report):
    mp.mp.dps = protocol["dps"]
    integral_tol = mp.mpf(protocol["direct_integral_relative_tolerance"])
    constant_tol = mp.mpf(protocol["constant_relative_tolerance"])
    def check(name, predicate, **detail):
        records.append({"name": name, "passed": bool(predicate), **detail})
    report["small_bank_cases"] = []
    for index, (bank, influence, delta) in enumerate(itertools.product(
            protocol["banks"], protocol["off_diagonal_influences"], protocol["preparation_durations"])):
        tau = delta*protocol["recovery_fraction"]
        influences = [[0, influence], [influence, 0]]
        result = compile_bound(protocol["recoveries"], protocol["hazard_upper"], influences,
                               bank["rates"], bank["weights"], delta, tau, protocol["dps"])
        higher = compile_bound(protocol["recoveries"], protocol["hazard_upper"], influences,
                               bank["rates"], bank["weights"], delta, tau, 160)
        errors = {k: abs(mp.mpf(result[k])-mp.mpf(higher[k]))/(1+abs(mp.mpf(higher[k])))
                  for k in ("C", "D", "epsilon", "eta", "log_eta", "success_probability")}
        check(f"precision:{index}", max(errors.values()) <= constant_tol,
              maximum_scaled_error=mp.nstr(max(errors.values()), 12))
        epsilon, p, eta, d, c = [mp.mpf(result[k]) for k in ("epsilon", "success_probability", "eta", "D", "C")]
        amplitudes, rates = list(map(mp.mpf, result["amplitudes"])), list(map(mp.mpf, bank["rates"]))
        mass = direct_waiting_moment(amplitudes, rates, mp.mpf(0))
        moment = direct_waiting_moment(amplitudes, rates, eta)
        check(f"waiting_mass:{index}", abs(mass+mp.exp(-c)-1) <= integral_tol)
        upper = -mp.expm1(-c)+2*eta*d
        check(f"waiting_moment:{index}", moment <= upper+integral_tol)
        failure = mp.exp(eta*delta)*((1-epsilon)+epsilon*moment)
        check(f"cycle_gap:{index}", failure <= 1-p/2+integral_tol)
        check(f"eta_definition:{index}", 0 < eta <= min(rates)/2 and eta*(delta+2*epsilon*d) <= p/2*(1+constant_tol))
        arrival_moment = p*mp.exp(eta*delta)/(1-failure)
        check(f"alignment_moment:{index}", arrival_moment <= 2*mp.exp(eta*delta)*(1+integral_tol))
        record = {"index": index, "rates": bank["rates"], "weights": bank["weights"],
                  "influence": influence, "constants": result,
                  "direct_finite_waiting_mass": mp.nstr(mass, 70),
                  "direct_finite_waiting_moment": mp.nstr(moment, 70),
                  "direct_failure_cycle_moment": mp.nstr(failure, 70)}
        report["small_bank_cases"].append(record)
    source = ROOT/protocol["source_memory_path"]
    raw = source.read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob != protocol["source_memory_git_blob"]:
        raise ValueError("memory constructor identity mismatch")
    spec = importlib.util.spec_from_file_location("regeneration_memory_source", source)
    memory = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = memory
    spec.loader.exec_module(memory)
    report["actual_banks"] = []
    for tolerance in protocol["positive_bank_tolerances"]:
        bank = memory.from_tolerance(tolerance)
        entry = {"requested_kernel_tolerance": tolerance, "modes": bank.size,
                 "kernel_real_arithmetic_bound": bank.uniform_error_bound,
                 "rates_hex": [float(v).hex() for v in bank.rates],
                 "weights_hex": [float(v).hex() for v in bank.weights], "profiles": {}}
        for profile in protocol["actual_bank_profiles"]:
            coefficients = bank.weights
            influence = protocol["actual_bank_influence_sum"]/2
            result = compile_bound(protocol["recoveries"], protocol["hazard_upper"], [[0, influence], [influence, 0]],
                bank.rates, coefficients, protocol["actual_bank_delta"], protocol["actual_bank_recovery_window"], protocol["dps"],
                coefficient_profile="normalized" if profile == "lowpass" else "raw")
            p, eta, epsilon, d = [mp.mpf(result[k]) for k in ("success_probability", "eta", "epsilon", "D")]
            check(f"actual:positive:{tolerance}:{profile}", p > 0 and eta > 0 and all(mp.isfinite(mp.mpf(result[k])) for k in ("C", "D", "log_eta")))
            ratio = eta*(mp.mpf(result["delta"])+2*epsilon*d)/p
            check(f"actual:moment_condition:{tolerance}:{profile}", ratio <= mp.mpf('.5')*(1+constant_tol), ratio=mp.nstr(ratio, 20))
            result["normalized_bound_at_1e8"] = normalized_distance_bound(result, 1e8)
            entry["profiles"][profile] = result
        report["actual_banks"].append(entry)
    report["zero_firing_counterexample"] = []
    for t in protocol["negative_control_dates"]:
        gap = mp.exp(-mp.mpf(t))
        check(f"no_tv_upgrade:{t}", 0 < gap < 1)
        report["zero_firing_counterexample"].append({"time": t, "exact_W1": mp.nstr(gap, 60), "exact_TV": 1})
    base = dict(recoveries=[.5], hazard_upper=[1], influences=[[1]], rates=[1], coefficients=[1])
    invalid = [{"recoveries": [0]}, {"hazard_upper": [-1]}, {"influences": [[-1]]},
               {"rates": [0]}, {"coefficients": [0]}, {"rates": [float('nan')]},
               {"delta": 0}, {"recovery_window": 2}, {"dps": 10}, {"influences": [[1, 2]]}]
    for index, change in enumerate(invalid):
        rejected = False
        try:
            compile_bound(**{**base, **change})
        except ValueError:
            rejected = True
        check(f"invalid:{index}", rejected)


def main():
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    version = 1
    while (HERE/f"RESULTS.local.v{version}.json").exists():
        version += 1
    result_path = HERE/f"RESULTS.local.v{version}.json"
    records, report = [], {"schema": "hepta.hcsn.memory-regeneration.results.v1",
        "environment": {"execution": "local CPU", "python": platform.python_version(), "numpy": np.__version__, "mpmath": mp.__version__},
        "source_sha256": {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in ("bounds.py", "qualify.py", "PROTOCOL.json")}}
    started = time.perf_counter()
    try:
        run(protocol, records, report)
    except Exception:
        report["execution_error"] = traceback.format_exc()
    report.update({"checks": records, "check_count": len(records), "passed_count": sum(x["passed"] for x in records),
                   "passed": all(x["passed"] for x in records) and "execution_error" not in report,
                   "elapsed_seconds": time.perf_counter()-started})
    with result_path.open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(result_path), "passed": report["passed"], "checks": report["check_count"],
                      "passed_count": report["passed_count"], "elapsed_seconds": report["elapsed_seconds"], "execution_error": report.get("execution_error")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
