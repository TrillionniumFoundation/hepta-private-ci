#!/usr/bin/env python3
"""Retained replay of six fixed constant-boundary FV/B3/FIFO oracle grids."""
from time import perf_counter, process_time

WALL_START, CPU_START = perf_counter(), process_time()

import hashlib
import json
import os
from pathlib import Path
import platform
import sys

import numpy as np
import scipy
from scipy.linalg import solve_banded


def reference(mu, diffusion, discount_rate, length, delay, gap):
    beta = mu / (2 * diffusion)
    z = np.sqrt(beta * beta + discount_rate / diffusion)
    hit = np.exp(-beta * gap) * np.sinh(z * (length - gap)) / np.sinh(z * length)
    hit_db = hit * (beta + z / np.tanh(z * (length - gap)))
    discount = np.exp(-discount_rate * delay)
    denominator = 1 - discount * hit
    return {
        "beta": float(beta), "z": float(z), "delay_discount": float(discount),
        "hit": float(hit), "hit_db": float(hit_db),
        "count": float(hit / denominator),
        "count_db": float(hit_db / denominator**2),
    }


def grid(level, parameters, oracle):
    started, cpu = perf_counter(), process_time()
    mu, diffusion = parameters["mu"], parameters["D"]
    q, gap = parameters["q"], parameters["gap"]
    cells, h, dt = 40 * 2**level, 0.05 / 2**level, 0.0125 / 4**level
    age = 8 * 4**level
    right, left = diffusion / h**2 + mu / (2*h), diffusion / h**2 - mu / (2*h)
    kill, qh = 2 * diffusion / h**2, np.expm1(q * dt) / dt
    diagonal = np.full(cells, right + left + qh)
    diagonal[0], diagonal[-1] = right + kill + qh, left + kill + qh
    matrix = np.zeros((3, cells))
    matrix[0, 1:], matrix[1], matrix[2, :-1] = -right, diagonal, -left
    rhs = np.zeros(cells)
    rhs[0] = kill
    values = solve_banded((1, 1), matrix, rhs)
    residual = diagonal * values - rhs
    residual[:-1] -= right * values[1:]
    residual[1:] -= left * values[:-1]
    coordinate = gap / h - 0.5
    base = int(np.floor(coordinate))
    t = coordinate - base
    weights = np.array([(1-t)**3, 3*t**3-6*t*t+4,
                        -3*t**3+3*t*t+3*t+1, t**3]) / 6
    weights_db = -np.array([-(1-t)**2/2, 1.5*t*t-2*t,
                           -1.5*t*t+t+0.5, t*t/2]) / h
    locations = h * (np.arange(base-1, base+3) + 0.5)
    assert 0 <= base-1 and base+3 <= cells
    assert right >= 0 and left >= 0
    outgoing = dt * max(right + left, right + kill, left + kill)
    assert outgoing <= 1 and np.isfinite(values).all()
    hit = float(weights @ values[base-1:base+3])
    hit_db = float(weights_db @ values[base-1:base+3])
    denominator = 1 - oracle["delay_discount"] * hit
    assert denominator > 0
    count, count_db = hit / denominator, hit_db / denominator**2
    observed = {"hit": hit, "hit_db": hit_db, "count": count, "count_db": count_db}
    return {
        "level": level, "active_cells": cells, "age_cells": age, "h": h, "dt": dt,
        "right_rate": right, "left_rate": left, "kill_rate": kill,
        "modified_discount_rate": float(qh), "maximum_outgoing_probability": outgoing,
        "fixed_delay": age*dt, "reset_indices": list(range(base-1, base+3)),
        "reset_weights": weights.tolist(), "reset_boundary_derivatives": weights_db.tolist(),
        "reset_mass": float(weights.sum()), "reset_mean": float(weights @ locations),
        "reset_variance": float(weights @ (locations-gap)**2),
        "reset_derivative_mass": float(weights_db.sum()),
        "linear_residual_max_absolute": float(np.max(np.abs(residual))),
        "linear_residual_scaled": float(np.max(np.abs(residual)) / (1 + np.max(np.abs(rhs)))),
        "renewal_denominator": denominator, "observed": observed,
        "absolute_error": {name: abs(value-oracle[name]) for name, value in observed.items()},
        "wall_seconds": perf_counter()-started, "cpu_seconds": process_time()-cpu,
    }


def main():
    if len(sys.argv) > 2:
        raise SystemExit("usage: verify.py [output_directory]")
    destination = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).resolve().parent
    destination.mkdir(parents=True, exist_ok=True)
    parameters = {"mu": -0.5, "D": 0.03125, "q": 0.5, "L": 2.0,
                  "tau": 0.1, "gap": 0.45, "levels": list(range(6))}
    oracle = reference(*(parameters[k] for k in ["mu", "D", "q", "L", "tau", "gap"]))
    rows = [grid(n, parameters, oracle) for n in parameters["levels"]]
    for previous, row in zip(rows, rows[1:]):
        row["previous_to_current_error_ratio"] = {
            name: previous["absolute_error"][name] / error
            for name, error in row["absolute_error"].items()
        }
    result = {
        "schema": "hcsn.constant-boundary-oracle.v1",
        "status": "retained replay of previously explored six levels; parameters unchanged",
        "arithmetic": "float64; analytic references evaluated numerically",
        "parameters": parameters, "analytic_reference": oracle, "rows": rows,
        "environment": {
            "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform(), "machine": platform.machine(),
            "thread_environment": {key: os.environ.get(key) for key in
                                   ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]},
        },
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "constant boundary, finite corridor, discounted event count and boundary derivative",
    }
    output = destination / "RESULTS.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    timing = {
        "wall_seconds": perf_counter()-WALL_START, "cpu_seconds": process_time()-CPU_START,
        "includes": "imports, environment and source recording, six solves, RESULTS.json write",
        "excludes": "interpreter startup before first timer; TIMING.json write; orchestration",
        "result_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }
    (destination / "TIMING.json").write_text(json.dumps(timing, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"oracle": oracle, "finest": rows[-1]["absolute_error"], "timing": timing}))


if __name__ == "__main__":
    main()
