"""Run the frozen phase/deterministic-delay comparison; create a new result file."""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy

from phase_reference import (
    bump_samples, deterministic_oracle, generator, initial_columns,
    poisson_cycle_oracle, propagate,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(protocol):
    gates = protocol["gates"]
    records, releases, cycles, guard_records = [], [], [], []
    mass_error, minimum_probability, oracle_mass_error = 0.0, 0.0, mp.mpf(0)
    propagation_count = 0
    before_wall, before_cpu = time.perf_counter(), time.process_time()
    for model in protocol["models"]:
        rate, h = model["active_rate"], model["refractory"]
        ages = [None if fraction is None else fraction * h for fraction in protocol["initial_age_over_h"]]
        times = [ratio * h for ratio in protocol["time_over_h"]]
        oracle = {(t, z): deterministic_oracle(rate, h, t, z) for t in times for z in ages}
        with mp.workdps(80):
            for value in oracle.values():
                oracle_mass_error = max(oracle_mass_error, abs(value[2] - 1))
        for m in protocol["phase_counts"]:
            initial = initial_columns(h, m, ages)
            q = generator(rate, h, m)
            assert np.max(np.abs(np.asarray(q.sum(axis=1)).ravel())) == 0
            f = bump_samples(m)
            for t in times:
                states = propagate(rate, h, m, t, initial)
                propagation_count += 1
                mass_error = max(mass_error, float(np.max(np.abs(states.sum(axis=0) - 1))))
                minimum_probability = min(minimum_probability, float(np.min(states)))
                values = f @ states
                for j, z in enumerate(ages):
                    reference = float(oracle[t, z][0])
                    off_grid = z is not None and not (z / h * m).is_integer()
                    bound = 12 * t / (m * h) + (3 / m**2 if off_grid else 0)
                    error = abs(float(values[j]) - reference)
                    records.append({
                        "model": model["id"], "m": m, "t": t, "initial_age": z,
                        "value": float(values[j]), "reference": reference,
                        "reference_decimal": mp.nstr(oracle[t, z][0], 70),
                        "absolute_error": error, "theory_bound": bound,
                        "within_bound_plus_roundoff_allowance": error <= bound + gates["weak_bound_float_allowance"],
                    })
                if t == h:
                    with mp.workdps(80):
                        survive = float(mp.gammainc(m, m, mp.inf) / mp.gamma(m))
                    actual_error = 1 - float(states[0, 1])
                    releases.append({"model": model["id"], "m": m, "active_indicator_error": actual_error,
                                     "provable_erlang_survival_lower_bound": survive,
                                     "lower_bound_holds": actual_error + gates["release_inequality_allowance"] >= survive})
    for m in protocol["cycle_oracle"]["phase_counts"]:
        for t in protocol["cycle_oracle"]["time_over_h"]:
            actual = propagate(m, 1.0, m, t, initial_columns(1.0, m, [None]))[:, 0]
            reference, tail, terms = poisson_cycle_oracle(m, t)
            error = float(np.max(np.abs(actual - np.array([float(x) for x in reference]))))
            cycles.append({"m": m, "t": t, "max_abs_error": error,
                           "oracle_poisson_tail_bound": mp.nstr(tail, 70), "oracle_terms": terms,
                           "passed": error <= gates["cycle_linf_error"]})
    good = initial_columns(1.0, 8, [None])
    bad_mass, bad_negative = good * 0.9, good.copy()
    bad_negative[1, 0] = -0.1
    checks = [
        ("negative_rate", lambda: generator(-1, 1, 8)),
        ("nan_rate", lambda: generator(float("nan"), 1, 8)),
        ("infinite_rate", lambda: generator(float("inf"), 1, 8)),
        ("zero_h", lambda: generator(1, 0, 8)),
        ("negative_h", lambda: generator(1, -1, 8)),
        ("nan_h", lambda: generator(1, float("nan"), 8)),
        ("infinite_h", lambda: generator(1, float("inf"), 8)),
        ("overflow_phase_rate", lambda: generator(1, 5e-324, 8)),
        ("fractional_phases", lambda: generator(1, 1, 8.0)),
        ("boolean_phases", lambda: generator(1, 1, True)),
        ("zero_phases", lambda: generator(1, 1, 0)),
        ("excess_phases", lambda: generator(1, 1, 513)),
        ("negative_time", lambda: propagate(1, 1, 8, -1, good)),
        ("nan_time", lambda: propagate(1, 1, 8, float("nan"), good)),
        ("excess_work", lambda: propagate(1, 1, 8, 1000, good)),
        ("negative_age", lambda: initial_columns(1, 8, [-0.1])),
        ("age_at_release", lambda: initial_columns(1, 8, [1.0])),
        ("nonfinite_age", lambda: initial_columns(1, 8, [float("inf")])),
        ("missing_mass", lambda: propagate(1, 1, 8, 1, bad_mass)),
        ("negative_mass", lambda: propagate(1, 1, 8, 1, bad_negative)),
    ]
    for name, action in checks:
        try:
            action()
        except ValueError as exc:
            guard_records.append({"name": name, "rejected": True, "reason": str(exc)})
        else:
            guard_records.append({"name": name, "rejected": False})
    absorbing = propagate(0, 1, 8, 2, initial_columns(1, 8, [None]))[:, 0]
    zero_rate_ok = bool(np.max(np.abs(absorbing - np.eye(9)[0])) <= gates["mass_error"])
    passed = (
        mass_error <= gates["mass_error"] and minimum_probability >= gates["probability_floor"]
        and oracle_mass_error <= mp.mpf(gates["oracle_mass_error"])
        and all(r["within_bound_plus_roundoff_allowance"] for r in records)
        and all(r["lower_bound_holds"] for r in releases)
        and all(r["passed"] for r in cycles)
        and all(r["rejected"] for r in guard_records) and zero_rate_ok
    )
    trend = [{"m": m, "max_abs_error": max(r["absolute_error"] for r in records if r["m"] == m)}
             for m in protocol["phase_counts"]]
    return {
        "schema": protocol["schema"], "status": "passed" if passed else "failed",
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "mpmath": mp.__version__, "platform": platform.platform()},
        "summary": {"smooth_queries": len(records), "full_probability_propagations": propagation_count,
                    "independent_cycle_controls": len(cycles), "release_counterexamples": len(releases),
                    "guard_checks": len(guard_records), "zero_rate_absorbing_control": zero_rate_ok,
                    "maximum_probability_mass_error": mass_error, "minimum_probability": minimum_probability,
                    "deterministic_oracle_mass_error": mp.nstr(oracle_mass_error, 70),
                    "maximum_cycle_linf_error": max(r["max_abs_error"] for r in cycles)},
        "mesh_summary": trend, "smooth_results": records, "release_counterexamples": releases,
        "independent_cycles": cycles, "guard_results": guard_records,
        "cost": {"wall_seconds": time.perf_counter() - before_wall, "cpu_seconds": time.process_time() - before_cpu},
        "limits": protocol["limits"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("PROTOCOL.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("output already exists; preserve all previous evidence")
    sources = [Path(__file__).resolve(), Path(__file__).with_name("phase_reference.py").resolve(), args.protocol.resolve()]
    before = {p.name: digest(p) for p in sources}
    result = run(json.loads(args.protocol.read_text(encoding="utf-8")))
    after = {p.name: digest(p) for p in sources}
    result["source_sha256"] = before
    result["inputs_unchanged"] = before == after
    if before != after:
        result["status"] = "failed"
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2, allow_nan=False)
        output.write("\n")
    print(json.dumps({k: result[k] for k in ("status", "summary", "mesh_summary", "cost", "source_sha256", "inputs_unchanged")}, indent=2))
    raise SystemExit(0 if result["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
