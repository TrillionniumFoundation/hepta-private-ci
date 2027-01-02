"""Run frozen bounded qualification once; preserve raw outputs and failures."""
from fractions import Fraction
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np
import scipy

from model import Model
from oracles import Exact, integrate

ROOT = Path(__file__).resolve().parent
SIGNS = ("++++++++++++", "------------", "+-+-+-+-+-+-", "++++----++++", "+++++++++---", "+-++--+--++-")


def events(case):
    return [((1, 2, 4)[(j + case) % 3], (j + case) % 3, 1 if sign == "+" else -1)
            for j, sign in enumerate(SIGNS[case])]


def digest(state):
    raw = state.lower.tobytes() + state.upper.tobytes()
    raw += repr((state.model_id, state.ticks, state.lost_lower, state.lost_upper,
                 state.cumulative_lower, state.cumulative_upper)).encode()
    return hashlib.sha256(raw).hexdigest()


def covers(lo, value, hi):
    return Fraction.from_float(float(lo)) <= value <= Fraction.from_float(float(hi))


def exact_check(candidate, exact):
    failures = []
    for n, row in enumerate(exact.w):
        for i, value in enumerate(row):
            if not covers(candidate.lower[n, i], value, candidate.upper[n, i]):
                failures.append(f"w[{n},{i}]")
    if not covers(candidate.cumulative_lower, exact.cumulative, candidate.cumulative_upper):
        failures.append("cumulative")
    if Fraction.from_float(candidate.lost_lower) > exact.lost_lo:
        failures.append("lost_lower")
    if Fraction.from_float(candidate.lost_upper) < exact.lost_hi:
        failures.append("lost_upper")
    return failures


def boundary_checks():
    model = Model(4)
    initial = model.initial()
    bad = {"negative_time": replace(initial, ticks=-1),
           "boolean_time": replace(initial, ticks=True),
           "excess_time": replace(initial, ticks=4097),
           "broadcast_upper": replace(initial, upper=np.zeros((1, 4))),
           "complex_upper": replace(initial, upper=np.zeros((5, 4), dtype=complex)),
           "f32_lower": replace(initial, lower=np.zeros((5, 4), dtype=np.float32))}
    checks = {}
    for name, state in bad.items():
        try:
            model.validate(state)
            checks[name] = False
        except ValueError:
            checks[name] = True
    for value in (True, 1.0, np.int64(1)):
        name = "observation_" + type(value).__name__
        try:
            model.observe(initial, 1, 0, value)
            checks[name] = False
        except ValueError:
            checks[name] = True
    return checks


def main():
    frozen = json.loads((ROOT / "freeze_manifest_v1.json").read_text())
    for name, expected in frozen["files"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"frozen source changed: {name}")
    for name in ("records_v1.jsonl", "results_v1.json", "state_bounds_v1.npz", "failure_v1.json"):
        if (ROOT / name).exists():
            raise FileExistsError(f"refusing to replace original {name}")
    started = time.perf_counter()
    rows, exact_results, final_states, arrays = [], [], [], {}
    gates = {"fraction_enclosures": True, "cumulative_monotone": True,
             "forecast_immutable": True, "integral_agreement": True,
             "main_width": True, "interval_validity": True}
    with (ROOT / "records_v1.jsonl").open("x") as raw:
        def record(value):
            raw.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
            raw.flush()

        checks = boundary_checks()
        gates["input_boundaries"] = all(checks.values())
        record({"kind": "input_boundaries", "checks": checks})

        for cap in (4, 12, 24):
            model = Model(cap)
            oracle = Exact(cap, model.emission)
            for case in (0, 2, 3):
                candidate, exact = model.initial(), oracle.initial()
                all_failures, checked_weights = [], 0
                for step, event in enumerate(events(case)):
                    previous = (candidate.cumulative_lower, candidate.cumulative_upper)
                    candidate = model.observe(candidate, *event)
                    exact = oracle.observe(exact, *event)
                    failures = exact_check(candidate, exact)
                    checked_weights += (cap + 1) * 4
                    all_failures.extend({"step": step, "field": field} for field in failures)
                    gates["cumulative_monotone"] &= candidate.cumulative_lower >= previous[0] and candidate.cumulative_upper >= previous[1]
                    record({"kind": "fraction_step", "cap": cap, "case": case, "step": step,
                            "event": event, "failures": failures, "state_sha256": digest(candidate),
                            **model.summarize(candidate)})
                before = digest(candidate)
                forecast = model.predict(candidate, 2)
                reference = oracle.predict(exact, 2)
                failures = exact_check(forecast, reference)
                checked_weights += (cap + 1) * 4
                all_failures.extend({"step": "forecast", "field": field} for field in failures)
                gates["forecast_immutable"] &= digest(candidate) == before
                gates["fraction_enclosures"] &= not all_failures
                result = {"cap": cap, "case": case, "checked_weights": checked_weights,
                          "failures": all_failures, "forecast": model.summarize(forecast)}
                exact_results.append(result)
                record({"kind": "fraction_final", **result})

        model = Model(256)
        for case in range(len(SIGNS)):
            state = model.initial()
            for step, event in enumerate(events(case)):
                previous = (state.cumulative_lower, state.cumulative_upper)
                state = model.observe(state, *event)
                gates["cumulative_monotone"] &= state.cumulative_lower >= previous[0] and state.cumulative_upper >= previous[1]
                record({"kind": "main_step", "case": case, "step": step, "event": event,
                        "state_sha256": digest(state), **model.summarize(state)})
            arrays[f"case_{case}_lower"], arrays[f"case_{case}_upper"] = state.lower, state.upper
            final_states.append({"case": case, "model_id": state.model_id,
                                 "state_sha256": digest(state), **model.summarize(state)})
            before = digest(state)
            integral = integrate(events(case), model.emission)
            record({"kind": "gamma_integral", "case": case, **integral})
            for h_index, horizon in enumerate((2, 8)):
                summary = model.summarize(model.predict(state, horizon))
                probability = integral["plus"][h_index]
                lo, hi = summary["p_plus_interval"]
                distance = max(lo - probability, probability - hi, 0.0)
                tolerance = max(1e-9, 8 * (integral["quad_error"] + integral["prior_tail"]) / integral["evidence"])
                gates["integral_agreement"] &= distance <= tolerance
                gates["main_width"] &= summary["interval_width"] <= 1e-7
                row = {"case": case, "horizon_ticks": horizon, "integral_probability": probability,
                       "integral_distance_to_interval": distance, "integral_tolerance": tolerance, **summary}
                rows.append(row)
                record({"kind": "main_forecast", **row})
            gates["forecast_immutable"] &= digest(state) == before
            print(json.dumps({"completed_case": case}), flush=True)

    # Apply the existing complete-width budget separately to its reported sources.
    gates["truncation_budget_at_complete_width_limit"] = all(r["truncation_mass_upper"] <= 1e-7 for r in rows)
    gates["retained_f64_width_at_complete_width_limit"] = all(r["retained_numerical_width"] <= 1e-7 for r in rows)
    np.savez_compressed(ROOT / "state_bounds_v1.npz", **arrays)
    result = {"schema": "hepta.gamma-phase.qualification.v1", "gates": gates,
              "all_gates_pass": all(gates.values()), "frozen": frozen,
              "environment": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                              "platform": platform.platform()},
              "elapsed_seconds": time.perf_counter() - started,
              "distinct_fixed_traces": 6, "observations_per_trace": 12, "main_forecasts": len(rows),
              "fraction_checked_weights": sum(x["checked_weights"] for x in exact_results),
              "fraction_runs": exact_results, "forecasts": rows, "final_states": final_states,
              "no_fitting": True, "no_gpu": True, "original_fixed_rate_field_used": False,
              "limits": "Declared Gamma(2,2), fixed per-segment rate, independent discrete emissions; finite numerical qualification only."}
    with (ROOT / "results_v1.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"gates": gates, "elapsed_seconds": result["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        path = ROOT / "failure_v1.json"
        if not path.exists():
            path.write_text(json.dumps({"error": repr(error), "traceback": traceback.format_exc()}, sort_keys=True) + "\n")
        raise
