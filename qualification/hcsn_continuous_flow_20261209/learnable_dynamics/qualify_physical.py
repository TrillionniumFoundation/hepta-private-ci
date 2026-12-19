"""Fixed, data-free physical-parameter sensitivity qualification."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from moving_boundary_volterra import (
    Model, Boundary, PiecewiseLinearBoundary, solve, integrated, adjoint,
    spectral_density,
)
from physical_tangent import PARAMETERS, perturbed, solve_physical
from spectral_reference import affine_renewal, exit_density


def qualification():
    began = time.monotonic()
    model = Model()
    cases = {
        "sinusoidal": (model, Boundary()),
        "piecewise_linear": (model, PiecewiseLinearBoundary()),
        "affine": (model, replace(Boundary(), amplitude=0.0)),
        "unaligned_delay": (replace(model, delay=0.2037), Boundary()),
    }
    result = {"model": asdict(model), "cases": [], "mesh_diagnostics": [],
              "affine_spectral": [], "all_gates_pass": True,
              "scope": "Prescribed moving walls, complete typed exit renewal; no task data or training.",
              "test_data_reads": 0}
    step = 0.01
    for name, (current, boundary) in cases.items():
        parameters = ("delay",) if name == "unaligned_delay" else PARAMETERS
        reference = solve(current, boundary, step)["flow"]
        for parameter in parameters:
            found = solve_physical(current, boundary, step, parameter, retain=True)
            parity = float(np.max(np.abs(found["flow"] - reference)))
            totals = integrated(found["tangent"], step)
            reverse = np.array([adjoint(found, step, (1.0, 0.0)),
                                adjoint(found, step, (0.0, 1.0))])
            reverse_error = float(np.max(np.abs(totals - reverse)))
            scale = max(1.0, float(np.max(np.abs(found["tangent"]))))
            errors = []
            for epsilon in (1e-4, 1e-5, 1e-6):
                plus = solve(perturbed(current, parameter, epsilon), boundary, step)["flow"]
                minus = solve(perturbed(current, parameter, -epsilon), boundary, step)["flow"]
                difference = (plus - minus) / (2.0 * epsilon)
                absolute = float(np.max(np.abs(difference - found["tangent"])))
                errors.append({"epsilon": epsilon, "absolute_max": absolute,
                               "normalized_max": absolute / scale,
                               "cumulative_finite_difference": integrated(difference, step).tolist()})
            finite = bool(np.isfinite(found["flow"]).all() and np.isfinite(found["tangent"]).all())
            passed = bool(finite and parity <= 1e-14 and reverse_error <= 1e-10
                          and min(row["normalized_max"] for row in errors) <= 1e-6)
            entry = {"case": name, "parameter": parameter, "step": step,
                     "model": asdict(current), "boundary": asdict(boundary),
                     "gates_pass": passed, "forward_parity_max": parity,
                     "tangent_adjoint_max": reverse_error, "finite_differences": errors,
                     "cumulative_flow": integrated(found["flow"], step).tolist(),
                     "cumulative_tangent": totals.tolist(),
                     "omitted_birth_cumulative_tangent": integrated(found["omitted_birth"], step).tolist(),
                     "omitted_birth_max_discrepancy": float(np.max(np.abs(found["tangent"] - found["omitted_birth"]))),
                     "minimum_flow": float(found["flow"].min()),
                     "time": found["time"].tolist(), "flow": found["flow"].tolist(),
                     "tangent": found["tangent"].tolist()}
            result["cases"].append(entry)
            result["all_gates_pass"] = result["all_gates_pass"] and passed
            print(json.dumps({"case": name, "parameter": parameter, "passed": passed,
                              "best_fixed_fd_error": min(row["normalized_max"] for row in errors)}), flush=True)
    boundary = Boundary()
    initial_tangent = np.array(next(entry["tangent"] for entry in result["cases"]
        if entry["case"] == "sinusoidal" and entry["parameter"] == "initial"))
    reset_tangent = np.array(next(entry["tangent"] for entry in result["cases"]
        if entry["case"] == "sinusoidal" and entry["parameter"] == "reset"))
    boundary_translation = solve(model, boundary, step,
        Boundary(offset=1.0, slope=0.0, amplitude=0.0))["tangent"]
    result["translation_derivative_max"] = float(np.max(np.abs(
        initial_tangent + reset_tangent + boundary_translation)))
    for parameter in PARAMETERS:
        previous = None
        for grid in (0.02, 0.01, 0.005):
            found = solve_physical(model, boundary, grid, parameter)
            totals = integrated(found["tangent"], grid)
            result["mesh_diagnostics"].append({"parameter": parameter, "step": grid,
                "cumulative_tangent": totals.tolist(),
                "change_from_coarser_cumulative": None if previous is None else (totals - previous).tolist(),
                "time": found["time"].tolist(), "tangent": found["tangent"].tolist()})
            previous = totals
    affine = replace(boundary, amplitude=0.0)
    for grid in (0.02, 0.01, 0.005):
        spectral = affine_renewal(model, affine, grid)
        forward = solve(model, affine, grid)["flow"]
        entry = {"step": grid, "forward_max_difference": float(np.max(np.abs(spectral - forward))),
                 "cumulative_forward_difference": integrated(spectral - forward, grid).tolist(),
                 "sensitivities": []}
        for parameter in PARAMETERS:
            tangent = solve_physical(model, affine, grid, parameter)["tangent"]
            epsilon = 1e-5
            plus = affine_renewal(perturbed(model, parameter, epsilon), affine, grid)
            minus = affine_renewal(perturbed(model, parameter, -epsilon), affine, grid)
            spectral_fd = (plus - minus) / (2 * epsilon)
            entry["sensitivities"].append({"parameter": parameter, "epsilon": epsilon,
                "maximum_difference": float(np.max(np.abs(tangent - spectral_fd))),
                "cumulative_difference": integrated(tangent - spectral_fd, grid).tolist()})
        result["affine_spectral"].append(entry)
    overlap_times = np.array([0.01, 0.02, 0.03, 0.04]) * model.length**2 / model.sigma**2
    overlap_errors = []
    for fraction in (0.2, 0.4, 0.6, 0.8):
        points = fraction * model.length
        hybrid = exit_density(overlap_times, points, model.drift, model.sigma, model.length)
        eigen = spectral_density(overlap_times, points, model.drift, model.sigma, model.length, terms=180)
        overlap_errors.append(float(np.max(np.abs(hybrid - eigen))))
    result["image_eigen_overlap_max"] = max(overlap_errors)
    result["wall_seconds"] = time.monotonic() - began
    result["numpy_version"] = np.__version__
    root = Path(__file__).parent
    result["source_sha256"] = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in ("physical_tangent.py", "qualify_physical.py", "moving_boundary_volterra.py",
                     "spectral_reference.py", "PROTOCOL.md", "PRE_EXECUTION_REVIEW.md")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Qualification output must be new")
    result = qualification()
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"all_gates_pass": result["all_gates_pass"], "cases": len(result["cases"]),
                      "wall_seconds": result["wall_seconds"]}), flush=True)
    if not result["all_gates_pass"]:
        raise SystemExit(1)
