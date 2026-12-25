"""One sealed dimensionless BVP successor; independent of kernel producer."""
import hashlib
import json
import os
import platform
import sys
import time
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import solve_bvp

BASE = Path(__file__).resolve().parent
D, M, REFRACTORY = 0.004, 1.3, 0.05
RESET = np.array([0.15, 0.40, 0.65])
WEIGHTS = np.array([0.25, 0.50, 0.25])
INPUTS = [0.40 + 0.02*j for j in range(11)] + [0.5054776060880155]
EXPECTED = {
    "native_source/contract-edit/contract_edit.py":
        "d78b0eb9a20e67d45e4e85728e8e003f3e7bc7b165d0527e68990243101cfc6b",
    "native_source/theory/he_xiong_reference.py":
        "0a82fa1bd8bd8802a5c351a9b8a2e3223b3a7ca9d50acd8f12cbd1ce9141b78d",
}
SOURCE_NAMES = ["one", "equity_fraction", "loss_fraction"]
STATE_NAMES = ["T", "T_x", "dI_T", "dI_T_x"]
COMPONENTS = [source + ":" + state for source in SOURCE_NAMES
              for state in STATE_NAMES]
SCALES = np.tile([M*M/D, M/D, M**3/D**2, M*M/D**2], 3)
PRICE_DIAGNOSTIC = {"minimum_raw_equity": float("inf"),
                    "negative_equity_clip_cache_misses": 0,
                    "minimum_x": float("inf"), "maximum_x": -float("inf")}
START_WALL, START_CPU = time.perf_counter(), time.process_time()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    os.replace(temporary, path)


for relative, expected in EXPECTED.items():
    if sha256(BASE / relative) != expected:
        raise RuntimeError("Original financial source hash mismatch: " + relative)
seal = json.loads((BASE / "SEAL.json").read_text())
for item in seal["files"]:
    if sha256(BASE / item["path"]) != item["sha256"]:
        raise RuntimeError("Sealed file changed: " + item["path"])
sys.path.insert(0, str(BASE / "native_source" / "contract-edit"))
from contract_edit import prices, smooth_contract

CELL, CONTRACT_ERROR = smooth_contract(0.6, premium=0.08)


@lru_cache(maxsize=65536)
def scalar_source(x):
    equity, loss = [float(a) for a in prices(CELL, x)]
    PRICE_DIAGNOSTIC["minimum_raw_equity"] = min(
        PRICE_DIAGNOSTIC["minimum_raw_equity"], equity)
    PRICE_DIAGNOSTIC["minimum_x"] = min(PRICE_DIAGNOSTIC["minimum_x"], x)
    PRICE_DIAGNOSTIC["maximum_x"] = max(PRICE_DIAGNOSTIC["maximum_x"], x)
    if not np.isfinite([equity, loss]).all() or equity < -1e-10:
        raise ArithmeticError("Invalid financial source value at x=" + repr(x))
    bounded_loss = loss*loss/(loss*loss + 0.03**2)
    force = x + 0.1*equity + 0.6*bounded_loss
    if equity < 0:
        PRICE_DIAGNOSTIC["negative_equity_clip_cache_misses"] += 1
    clipped_equity = max(0.0, equity)
    return force, clipped_equity/(1.0 + clipped_equity), bounded_loss


def physical_sources(x):
    values = np.array([scalar_source(float(a)) for a in np.ravel(x)]).T
    return values[0], np.vstack([np.ones(values.shape[1]), values[1:]])


def make_system(protective_input):
    def fun(xi, state):
        force, sources = physical_sources(M*xi)
        coefficient = (M/D)*(force-protective_input)
        result = np.empty_like(state)
        for k in range(3):
            j = 4*k
            result[j] = state[j+1]
            result[j+1] = coefficient*state[j+1]-sources[k]
            result[j+2] = state[j+3]
            result[j+3] = coefficient*state[j+3]-state[j+1]
        return result

    def jac(xi, state):
        force, _ = physical_sources(M*xi)
        coefficient = (M/D)*(force-protective_input)
        result = np.zeros((12, 12, len(xi)))
        for k in range(3):
            j = 4*k
            result[j, j+1] = 1
            result[j+1, j+1] = coefficient
            result[j+2, j+3] = 1
            result[j+3, j+1] = -1
            result[j+3, j+3] = coefficient
        return result

    def physical_fun(x, state):
        force, sources = physical_sources(x)
        result = np.empty_like(state)
        for k in range(3):
            j = 4*k
            result[j] = state[j+1]
            result[j+1] = ((force-protective_input)*state[j+1]-sources[k])/D
            result[j+2] = state[j+3]
            result[j+3] = ((force-protective_input)*state[j+3]-state[j+1])/D
        return result
    return fun, jac, physical_fun


def bc(left, right):
    residual = np.empty(12)
    for k in range(3):
        j = 4*k
        residual[j:j+4] = [left[j], right[j+1], left[j+2], right[j+3]]
    return residual


def bc_jac(left, right):
    dl, dr = np.zeros((12, 12)), np.zeros((12, 12))
    for k in range(3):
        j = 4*k
        dl[j, j] = dl[j+2, j+2] = 1
        dr[j+1, j+1] = dr[j+3, j+3] = 1
    return dl, dr


def residuals(solution, scaled_fun, physical_fun):
    mesh = solution.x
    widths = np.diff(mesh)
    midpoint = mesh[:-1] + 0.5*widths
    offset = 0.5*widths*np.sqrt(3.0/7.0)
    scaled, physical = [], []
    conversion_error = 0.0
    for position in (midpoint, midpoint+offset, midpoint-offset):
        values = solution.sol(position)
        derivatives = solution.sol(position, 1)
        rhs = scaled_fun(position, values)
        physical_values = SCALES[:, None]*values
        physical_derivatives = (SCALES/M)[:, None]*derivatives
        physical_rhs = physical_fun(M*position, physical_values)
        expected_rhs = (SCALES/M)[:, None]*rhs
        conversion_error = max(conversion_error, float(np.max(
            np.abs(physical_rhs-expected_rhs)/(1+np.abs(physical_rhs)))))
        scaled.append((derivatives-rhs)/(1+np.abs(rhs)))
        physical.append((physical_derivatives-physical_rhs)/
                        (1+np.abs(physical_rhs)))

    def lobatto(points):
        return np.sqrt(0.5*((32.0/45)*points[0]**2 +
                           (49.0/90)*(points[1]**2+points[2]**2)))
    return lobatto(scaled), lobatto(physical), conversion_error


def residual_summary(component_rms, mesh):
    aggregate = np.sqrt(np.sum(component_rms**2, axis=0))
    worst_interval = int(np.argmax(aggregate))
    worst_component = int(np.argmax(component_rms[:, worst_interval]))
    per_component = []
    for j, name in enumerate(COMPONENTS):
        index = int(np.argmax(component_rms[j]))
        per_component.append({
            "component": name, "max_rms": float(component_rms[j, index]),
            "physical_interval": (M*mesh[index:index+2]).tolist()})
    return {
        "aggregate_max_rms": float(aggregate[worst_interval]),
        "worst_physical_interval": (M*mesh[worst_interval:worst_interval+2]).tolist(),
        "largest_component_in_worst_interval": COMPONENTS[worst_component],
        "component_maxima": per_component,
    }


def evaluate_output(solution):
    state = SCALES[:, None]*solution.sol(RESET/M)
    rewards = np.array([state[4*k] @ WEIGHTS for k in range(3)])
    sensitivities = np.array([state[4*k+2] @ WEIGHTS for k in range(3)])
    denominator = REFRACTORY + rewards[0]
    output = np.array([REFRACTORY, rewards[1], rewards[2]])/denominator
    derivative_i = np.array([
        -REFRACTORY*sensitivities[0],
        sensitivities[1]*denominator-rewards[1]*sensitivities[0],
        sensitivities[2]*denominator-rewards[2]*sensitivities[0],
    ])/denominator**2
    return {
        "mixed_rewards": rewards.tolist(),
        "mixed_physical_I_sensitivities": sensitivities.tolist(),
        "denominator": float(denominator),
        "output": output.tolist(),
        "derivative_physical_I": derivative_i.tolist(),
        "derivative_excitatory_u": (-D/M*derivative_i).tolist(),
        "reset_physical_state": state.tolist(),
    }


result = {
    "protocol": "One dimensionless successor; original physical run remains failed",
    "seal": seal,
    "environment": {"python": sys.version, "numpy": np.__version__,
                    "scipy": scipy.__version__, "platform": platform.platform()},
    "parameters": {"D": D, "M": M, "refractory": REFRACTORY,
                   "reset": RESET.tolist(), "weights": WEIGHTS.tolist(),
                   "inputs": INPUTS, "source_names": SOURCE_NAMES,
                   "contract_error": float(CONTRACT_ERROR),
                   "boundary": float(CELL.boundary), "initial_nodes": 513,
                   "max_nodes": 20000, "tol": 1e-8, "bc_tol": 1e-8},
    "original_physical_reference": {
        "accepted": False, "reported_status0_rows": 5,
        "reported_status1_rows": 7,
        "original_bytes_copied_to_this_directory": False},
    "complete": False, "all_reference_rows_accepted": False,
    "rows": [], "exceptions": [], "producer_output_seen": False,
}
arrays = {}
atomic_json(BASE/"progress.json", result)
for index, protective_input in enumerate(INPUTS):
    row_start = time.perf_counter()
    row = {"index": index, "I": protective_input,
           "u": (0.48-protective_input)*M/D, "accepted": False}
    caught = []
    try:
        fun, jac, physical_fun = make_system(protective_input)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            solution = solve_bvp(
                fun, bc, np.linspace(0.0, 1.0, 513), np.zeros((12, 513)),
                fun_jac=jac, bc_jac=bc_jac, tol=1e-8, bc_tol=1e-8,
                max_nodes=20000, verbose=0)
            scaled_rms, physical_rms, conversion_error = residuals(
                solution, fun, physical_fun)
            output = evaluate_output(solution)
        physical_state = SCALES[:, None]*solution.y
        boundary_scaled = bc(solution.y[:, 0], solution.y[:, -1])
        boundary_physical = bc(physical_state[:, 0], physical_state[:, -1])
        finite = bool(np.isfinite(solution.y).all() and
                      np.isfinite(scaled_rms).all() and
                      np.isfinite(physical_rms).all() and
                      np.isfinite(output["output"]).all() and
                      np.isfinite(output["derivative_excitatory_u"]).all())
        row.update({
            "status": int(solution.status), "success": bool(solution.success),
            "message": str(solution.message), "niter": int(solution.niter),
            "nodes": len(solution.x), "finite": finite,
            "solver_max_rms_residual": float(np.max(solution.rms_residuals)),
            "scaled_boundary_max": float(np.max(np.abs(boundary_scaled))),
            "physical_boundary_max": float(np.max(np.abs(boundary_physical))),
            "boundary_scaled": boundary_scaled.tolist(),
            "boundary_physical": boundary_physical.tolist(),
            "scaled_residual": residual_summary(scaled_rms, solution.x),
            "physical_residual": residual_summary(physical_rms, solution.x),
            "physical_rhs_conversion_max_normalized_error": conversion_error,
            "max_abs_scaled_state": np.max(np.abs(solution.y), axis=1).tolist(),
            "max_abs_physical_state": np.max(np.abs(physical_state), axis=1).tolist(),
            **output,
        })
        row["physical_residual_also_meets_old_1e_8"] = bool(
            row["physical_residual"]["aggregate_max_rms"] <= 1e-8)
        row["accepted"] = bool(
            solution.status == 0 and finite and
            row["scaled_boundary_max"] <= 1e-8 and
            row["physical_boundary_max"] <= 1e-8)
        prefix = "row_" + str(index).zfill(2) + "_"
        arrays[prefix+"xi"] = solution.x
        arrays[prefix+"scaled_state"] = solution.y
        arrays[prefix+"scaled_lobatto_component_rms"] = scaled_rms
        arrays[prefix+"physical_lobatto_component_rms"] = physical_rms
        arrays[prefix+"solver_rms"] = solution.rms_residuals
    except Exception as exc:
        row["exception"] = type(exc).__name__ + ": " + str(exc)
        result["exceptions"].append({"index": index, "exception": row["exception"]})
    row["warnings"] = [{"category": w.category.__name__, "message": str(w.message)}
                       for w in caught]
    row["wall_seconds"] = time.perf_counter()-row_start
    result["rows"].append(row)
    result["elapsed_wall_seconds"] = time.perf_counter()-START_WALL
    result["elapsed_cpu_seconds"] = time.process_time()-START_CPU
    result["price_diagnostic"] = dict(PRICE_DIAGNOSTIC)
    result["price_cache"] = scalar_source.cache_info()._asdict()
    atomic_json(BASE/"progress.json", result)
    np.savez_compressed(BASE/"checkpoint_arrays.npz", **arrays)
    print(json.dumps({"index": index, "I": protective_input,
                      "accepted": row["accepted"], "status": row.get("status"),
                      "nodes": row.get("nodes"),
                      "scaled_rms": row.get("scaled_residual", {}).get("aggregate_max_rms"),
                      "physical_rms": row.get("physical_residual", {}).get("aggregate_max_rms"),
                      "exception": row.get("exception")}, allow_nan=False), flush=True)

result["complete"] = len(result["rows"]) == len(INPUTS)
result["all_reference_rows_accepted"] = bool(
    result["complete"] and all(row["accepted"] for row in result["rows"]))
result["elapsed_wall_seconds"] = time.perf_counter()-START_WALL
result["elapsed_cpu_seconds"] = time.process_time()-START_CPU
result["price_diagnostic"] = dict(PRICE_DIAGNOSTIC)
result["price_cache"] = scalar_source.cache_info()._asdict()
np.savez_compressed(BASE/"final_arrays.npz", **arrays)
result["final_arrays"] = {
    "path": "final_arrays.npz", "sha256": sha256(BASE/"final_arrays.npz"),
    "bytes": (BASE/"final_arrays.npz").stat().st_size}
atomic_json(BASE/"results.json", result)
atomic_json(BASE/"progress.json", result)
print(json.dumps({"complete": result["complete"],
                  "all_reference_rows_accepted": result["all_reference_rows_accepted"],
                  "accepted_rows": sum(row["accepted"] for row in result["rows"]),
                  "elapsed_wall_seconds": result["elapsed_wall_seconds"],
                  "results_sha256": sha256(BASE/"results.json"),
                  "arrays_sha256": result["final_arrays"]["sha256"]}), flush=True)
