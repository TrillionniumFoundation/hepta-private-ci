"""Predeclared finite-generation checks with independent 80-digit oracles."""
import os
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import mpmath as mp
import numpy as np
import scipy

from renewal import Model, PARAMETERS, causal_reference, evaluate


CASES = [
    (Model(-.2, .6, .3, .55, .2037), 2.4),
    (Model(0., .6, .3, .55, .2), 2.4),
    (Model(.2, .6, .3, .55, .2037), 2.4),
    (Model(-.1, .8, .4, .35, .0113), 1.2),
]


def oracle(parameters, observation):
    mu, sigma, initial, reset, delay = parameters
    total_density, total_count = mp.mpf(0), mp.mpf(0)
    for generation in range(int(mp.floor(observation / delay)) + 1):
        elapsed = observation - generation * delay
        if elapsed <= 0:
            continue
        gap = initial + generation * reset
        root = sigma * mp.sqrt(elapsed)
        q = -(gap + mu * elapsed) / root
        v = (mu * elapsed - gap) / root
        normal = lambda value: mp.erfc(-value / mp.sqrt(2)) / 2
        total_density += gap * mp.exp(-q*q/2) / (sigma * mp.sqrt(2*mp.pi) * elapsed**mp.mpf("1.5"))
        total_count += normal(q) + mp.exp(-2*mu*gap/sigma**2) * normal(v)
    return total_density, total_count


def discrepancy(value, reference):
    error = abs(mp.mpf(float(value)) - reference)
    return {"value": float(value), "reference": mp.nstr(reference, 40),
            "absolute": float(error), "normalized": float(error / (1 + abs(reference))),
            "relative": float(error / abs(reference)) if reference else None}


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    started = datetime.now(timezone.utc).isoformat()
    mp.mp.dps = 80
    rows = []
    for index, (model, horizon) in enumerate(CASES):
        values = [mp.mpf(float(asdict(model)[key])) for key in PARAMETERS]
        times = [.01, .13, model.delay, model.delay + 1e-12, .51, 1.2, horizon]
        result = evaluate(model, times)
        for row, observation in enumerate(times):
            reference = oracle(values, mp.mpf(float(observation)))
            item = {"case": index, "time": observation,
                    "density": discrepancy(result["density"][row], reference[0]),
                    "count": discrepancy(result["count"][row], reference[1]),
                    "derivatives": {}}
            for pi, parameter in enumerate(PARAMETERS):
                def changed(value, output):
                    updated = values.copy()
                    updated[pi] = value
                    return oracle(updated, mp.mpf(float(observation)))[output]
                item["derivatives"][parameter] = {
                    name: discrepancy(result[name + "_gradient"][row, pi],
                                      mp.diff(lambda value: changed(value, oi), values[pi]))
                    for oi, name in enumerate(("density", "count"))}
            rows.append(item)
    value_error = max(row[name]["normalized"] for row in rows for name in ("density", "count"))
    gradient_error = max(val["normalized"] for row in rows
                         for derivative in row["derivatives"].values() for val in derivative.values())
    meshes = []
    for index, (model, horizon) in enumerate(CASES[:3]):
        for step in (.02, .01, .005):
            numerical = causal_reference(model, horizon, step)
            exact = evaluate(model, numerical["time"])
            flow_error = np.max(abs(numerical["density"] - exact["density"]) / (1 + abs(exact["density"])))
            count = np.trapezoid(numerical["density"], numerical["time"])
            count_error = abs(count - exact["count"][-1])
            gradient = numerical["delay_tangent"]
            gradient_error_mesh = np.max(abs(gradient - exact["density_gradient"][:, -1]) / (
                1 + abs(exact["density_gradient"][:, -1])))
            count_gradient = np.trapezoid(gradient, numerical["time"])
            meshes.append({"case": index, "step": step,
                "flow_normalized_error": float(flow_error), "count_absolute_error": float(count_error),
                "count": float(count), "exact_count": float(exact["count"][-1]),
                "delay_density_gradient_normalized_error": float(gradient_error_mesh),
                "delay_count_gradient": float(count_gradient),
                "exact_delay_count_gradient": float(exact["count_gradient"][-1, -1]),
                "omitted_birth_max_absolute_discrepancy": float(np.max(abs(
                    numerical["omitted_birth_tangent"] - gradient))),
                "minimum_flow": float(numerical["density"].min()),
                "exact_delay_count_gradient_nonpositive": bool(np.all(exact["count_gradient"][:, -1] <= 0))})
    timings = []
    model, horizon = CASES[0]
    grid = np.arange(481, dtype=float) * .005
    for repetition in range(5):
        methods = ("finite_generation", "causal_history") if repetition % 2 == 0 else ("causal_history", "finite_generation")
        for method in methods:
            start_wall, start_cpu = time.perf_counter(), time.process_time()
            result = evaluate(model, grid) if method == "finite_generation" else causal_reference(model, horizon, .005)
            elapsed_cpu, elapsed_wall = time.process_time() - start_cpu, time.perf_counter() - start_wall
            timings.append({"repetition": repetition, "method": method,
                            "wall_seconds": elapsed_wall, "cpu_seconds": elapsed_cpu,
                            "density_checksum": float(np.sum(result["density"]))})
    timing_summary = {method: {metric: {"median": float(np.median([x[metric] for x in timings if x["method"] == method])),
                                      "minimum": min(x[metric] for x in timings if x["method"] == method),
                                      "maximum": max(x[metric] for x in timings if x["method"] == method)}
                               for metric in ("cpu_seconds", "wall_seconds")}
                      for method in ("finite_generation", "causal_history")}
    passed = (value_error < 1e-9 and gradient_error < 1e-8 and all(
        row["flow_normalized_error"] < 1e-6 and row["count_absolute_error"] < 1e-4
        for row in meshes if row["step"] == .005))
    source = Path(__file__).resolve().parent
    result = {"schema": "hepta.hcsn.finite-renewal.v1", "passed": passed,
              "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
              "platform": platform.platform(), "compute": "current Linux research workspace, CPU reference only",
              "cases": [{**asdict(model), "horizon": horizon} for model, horizon in CASES],
              "oracle_dps": 80, "oracle_input_semantics": "exact binary64 values",
              "max_normalized_value_error": value_error,
              "max_normalized_gradient_error": gradient_error, "oracle_rows": rows,
              "mesh_comparisons": meshes, "timings": timings, "timing_summary": timing_summary,
              "total_wall_seconds": time.perf_counter() - wall,
              "total_cpu_seconds": time.process_time() - cpu,
              "source_sha256": {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                                for name in ("PROTOCOL.md", "THEORY.md", "renewal.py", "qualify.py")}}
    with (source / "result.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in (
        "passed", "max_normalized_value_error", "max_normalized_gradient_error",
        "mesh_comparisons", "timing_summary", "total_wall_seconds", "total_cpu_seconds")}, indent=2))


if __name__ == "__main__":
    main()
