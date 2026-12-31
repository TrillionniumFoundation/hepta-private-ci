"""Frozen finite-budget comparisons and independent interval qualification."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import mpmath as mp
from mpmath.ctx_iv import MPIntervalContext
import numpy as np
import scipy
from scipy.special import erfcx

from tools.hcsn.theta_memory_20261229.memory import PositiveMemory, from_window_parameter
from .projection import (from_variable_window, geometric_memory,
                         uniform_error_enclosure, _erfcx_interval)


PROTOCOL = {
    "A": [8.0, 12.0, 16.0, 24.0],
    "rho": 1.0,
    "calibration_log_times": [-70.0, 70.0, 4001],
    "evaluation_log_times": [-72.003, 72.017, 7003],
    "geometric_spacing_candidates": [0.08, 1.5, 121],
    "uniform_bound_targets": {"8.0": 1e-3, "12.0": 1e-5, "16.0": 1e-6},
    "interval_decimal_precision": 80,
    "minimum_claim": "positive-kernel approximation; no task or training superiority",
}


def timed_construct(function):
    start = time.perf_counter()
    output = function()
    return output, time.perf_counter() - start


def main(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    protocol_path = output / "PROTOCOL.json"
    protocol_text = json.dumps(PROTOCOL, indent=2, sort_keys=True) + "\n"
    if protocol_path.exists() and protocol_path.read_text() != protocol_text:
        raise ValueError("existing protocol differs")
    protocol_path.write_text(protocol_text)
    if (output / "RESULTS.json").exists():
        raise ValueError("use a fresh result directory")
    started, cpu_started = time.perf_counter(), time.process_time()
    calibration = np.exp(np.linspace(*PROTOCOL["calibration_log_times"]))
    evaluation = np.exp(np.linspace(*PROTOCOL["evaluation_log_times"]))
    calibration_reference, reference = erfcx(np.sqrt(calibration)), erfcx(np.sqrt(evaluation))
    spacings = np.geomspace(*PROTOCOL["geometric_spacing_candidates"])
    panels, spectrum = [], {}
    for A in PROTOCOL["A"]:
        (memory, info), construct_seconds = timed_construct(lambda: from_variable_window(A))
        start = time.perf_counter()
        calibration_errors = []
        for spacing in spacings:
            candidate = geometric_memory(memory.size, float(spacing))
            calibration_errors.append(float(np.max(abs(candidate.kernel(calibration) - calibration_reference))))
        best = int(np.argmin(calibration_errors))
        geometric, geometric_construct = timed_construct(
            lambda: geometric_memory(memory.size, float(spacings[best])))
        geometric_search = time.perf_counter() - start
        old, old_construct = timed_construct(lambda: from_window_parameter(A))
        q_error = float(np.max(abs(memory.kernel(evaluation) - reference)))
        g_error = float(np.max(abs(geometric.kernel(evaluation) - reference)))
        m5_error = float(np.max(abs(old.kernel(evaluation) - reference)))
        result = {"construction": info, "variable_construct_seconds": construct_seconds,
                  "variable_sample_max_abs_error": q_error,
                  "geometric_modes": geometric.size,
                  "geometric_selected_spacing": float(spacings[best]),
                  "geometric_calibration_error": calibration_errors[best],
                  "geometric_construct_seconds": geometric_construct,
                  "geometric_search_seconds": geometric_search,
                  "geometric_search_candidates": len(spacings),
                  "geometric_sample_max_abs_error": g_error,
                  "variable_over_geometric_sample_error": q_error / g_error,
                  "old_M5_same_A_modes": old.size,
                  "old_M5_same_A_sample_max_abs_error": m5_error,
                  "old_M5_construct_seconds": old_construct}
        spectrum[str(A)] = {"rates": memory.rates.tolist(), "weights": memory.weights.tolist(),
                            "geometric_rates": geometric.rates.tolist(),
                            "geometric_weights": geometric.weights.tolist()}
        if str(A) in PROTOCOL["uniform_bound_targets"]:
            start = time.perf_counter()
            result["uniform_bound"] = uniform_error_enclosure(
                memory, tolerance=PROTOCOL["uniform_bound_targets"][str(A)])
            result["uniform_bound_seconds"] = time.perf_counter() - start
        panels.append(result)
        print(json.dumps({"completed_A": A, "modes": memory.size,
                          "Q4_error": q_error, "geometric_error": g_error,
                          "all_time": result.get("uniform_bound")}), flush=True)
    ctx = MPIntervalContext()
    ctx.dps = 80
    checks = []
    with mp.workdps(140):
        for x in np.concatenate(([0.0, 8.0, 8.000001], np.geomspace(1e-12, 1e6, 41))):
            bound = _erfcx_interval(ctx, ctx.mpf(float(x)))
            value = mp.exp(mp.mpf(float(x)) ** 2) * mp.erfc(float(x))
            contained = mp.mpf(bound.a._mpi_[0]) <= value <= mp.mpf(bound.b._mpi_[1])
            checks.append({"name": "erfcx_interval_reference", "argument": float(x),
                           "passed": bool(contained)})
    selected, _ = from_variable_window(12.0)
    dates = np.cumsum(np.geomspace(0.001, 1.7, 37))
    impulses = np.cos(np.arange(len(dates)) * 1.31) / 37
    state, previous, largest = selected.initial(), 0.0, 0.0
    for i, date in enumerate(dates):
        state = selected.step(state, float(date - previous), impulse=float(impulses[i]))
        actual = float(selected.output(state))
        exact = float(erfcx(np.sqrt(date - dates[:i + 1])) @ impulses[:i + 1])
        largest = max(largest, abs(actual - exact))
        previous = date
    kernel_bound = panels[1]["uniform_bound"]["uniform_error_upper"]
    checks.append({"name": "inherited_state_api_irregular_impulse_convolution",
                   "passed": largest <= kernel_bound * float(sum(abs(impulses))) + 1e-13,
                   "error": largest, "kernel_BV_bound": kernel_bound * float(sum(abs(impulses)))})
    for rho in [0.2, 3.0, 100.0]:
        scaled, _ = from_variable_window(12.0, rho=rho)
        error = float(np.max(abs(scaled.kernel(evaluation / rho ** 2) - selected.kernel(evaluation))))
        checks.append({"name": "rho_scaling_at_materialized_F64", "rho": rho,
                       "passed": error < 2e-14, "error": error})
    bad = uniform_error_enclosure(PositiveMemory([1.0], [1.0], "single-mode-negative-control"),
                                 tolerance=0.02)
    checks.append({"name": "single_mode_all_time_rejection", "passed": not bad["accepted"],
                   "result": bad})
    invalid = [lambda: from_variable_window(7), lambda: from_variable_window(12, rho=0),
               lambda: from_variable_window(12, max_modes=10),
               lambda: uniform_error_enclosure(selected, tolerance=1e-6, max_points=2),
               lambda: uniform_error_enclosure(selected, tolerance=float("nan")),
               lambda: geometric_memory(10, 0.3)]
    for i, function in enumerate(invalid):
        rejected = False
        try:
            function()
        except ValueError:
            rejected = True
        checks.append({"name": "invalid_or_overbudget", "case": i, "passed": rejected})
    sources = [Path(__file__), Path(__file__).with_name("projection.py"),
               Path(__file__).parents[1] / "theta_memory_20261229" / "memory.py"]
    result = {"protocol": PROTOCOL, "comparisons": panels, "checks": checks,
              "all_checks_passed": all(x["passed"] for x in checks),
              "all_requested_bounds_passed": all(x.get("uniform_bound", {}).get("accepted", True)
                                                 for x in panels),
              "all_same_budget_sample_comparisons_won_by_Q4": all(
                  x["variable_sample_max_abs_error"] < x["geometric_sample_max_abs_error"] for x in panels),
              "wall_seconds": time.perf_counter() - started,
              "cpu_seconds": time.process_time() - cpu_started,
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "mpmath": mp.__version__,
                              "platform": platform.platform()},
              "source_sha256": {str(x.relative_to(Path(__file__).parents[3])):
                  hashlib.sha256(x.read_bytes()).hexdigest() for x in sources}}
    (output / "SPECTRA.json").write_text(json.dumps(spectrum, indent=2) + "\n")
    (output / "RESULTS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": result["all_checks_passed"],
                      "all_bounds": result["all_requested_bounds_passed"],
                      "all_Q4_wins": result["all_same_budget_sample_comparisons_won_by_Q4"],
                      "seconds": result["wall_seconds"]}), flush=True)
    if not result["all_checks_passed"] or not result["all_requested_bounds_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
