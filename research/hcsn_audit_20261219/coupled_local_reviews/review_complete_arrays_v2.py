"""Recompute saved-array diagnostics and all 896 node residuals, without solving."""
import argparse
import json
import math
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
import numpy as np
from complete_coupled_n512_local_v2 import check_items, dump, identity, verify
from coupled_renewal import affine_flux, boundary_at, controller, history_rhs
from qualify_coupled_renewal import absolute_rate_integral, density_record


def review_grid(folder, n, cfg):
    p = cfg["parameters"]
    row_path = folder / f"negative_flux_feedback_{n}.json"
    array_path = folder / f"negative_flux_feedback_{n}.npz"
    row = json.loads(row_path.read_text())
    with np.load(array_path, allow_pickle=False) as archive:
        saved = {name: archive[name].copy() for name in archive.files}
    if not all(np.isfinite(value).all() for value in saved.values()):
        raise ValueError("Non-finite saved array")
    t, j, w = (saved[name] for name in ("times", "flux_nodes", "velocity_nodes"))
    if len(t) != n + 1 or len(row["nodes"]) != n or row["intervals"] != n:
        raise ValueError("Saved grid size differs")
    gate = cfg["acceptance"]["node_equation_residual_absolute"]
    nodes = []
    for k in range(1, n + 1):
        knots, flux, velocity = t[:k+1], j[:k+1], w[:k+1]
        b = float(boundary_at(t[k], knots, velocity, p["b0"]))
        residual = np.array([
            j[k] - history_rhs(t[k], knots, flux, velocity, p, cfg["gauss_order"]),
            w[k] - controller(t[k], b, j[k], p),
        ])
        original = row["nodes"][k - 1]
        nodes.append({
            "node": k, "solver_success_flag": original["solver_success_flag"],
            "stored_verified": original["verified"],
            "recomputed_residual": residual.tolist(), "stored_residual": original["node_residual"],
            "maximum_difference": float(np.max(abs(residual - np.asarray(original["node_residual"])))),
            "equation_gate_passed": bool(np.isfinite(residual).all() and np.max(abs(residual)) <= gate),
        })
    samples = np.unique(np.r_[t, *(t[:-1] + f * np.diff(t) for f in cfg["interior_cell_fractions"]),
                               np.arange(1, math.ceil(p["horizon"] / p["delay"])) * p["delay"]])
    js, ws = np.interp(samples, t, j), np.interp(samples, t, w)
    bs = boundary_at(samples, t, w, p["b0"])
    exact_j = affine_flux(samples, p)
    exact_b = p["b0"] + p["target_speed"] * samples
    rhs = np.array([history_rhs(s, t, j, w, p, cfg["gauss_order"]) for s in samples])
    rhs48 = np.array([history_rhs(s, t, j, w, p, cfg["independent_rule_order"]) for s in samples])
    residual_j, residual_w = js - rhs48, ws - controller(samples, bs, js, p)
    arrays, density = density_record(p, t, j, w)
    arrays.update({
        "times": np.linspace(0, p["horizon"], n + 1), "sample_times": samples,
        "flux_sample": js, "velocity_sample": ws, "boundary_sample": bs,
        "reference_flux": exact_j, "reference_boundary": exact_b,
        "sampled_flux_residual": residual_j, "sampled_velocity_residual": residual_w,
        "rhs_primary_rule": rhs, "rhs_check_rule": rhs48,
        "exact_node_flux_interpolation": np.interp(samples, t, affine_flux(t, p)),
    })
    array_checks = []
    for name, actual in arrays.items():
        difference = float(np.max(abs(actual - saved[name]))) if actual.shape == saved[name].shape else None
        array_checks.append({"name": name, "maximum_absolute_difference": difference,
                             "passed": difference is not None and difference <= gate})
    scalars = {
        "h": p["horizon"] / n, "flux_sup_sample": float(np.max(abs(js - exact_j))),
        "velocity_sup_sample": float(np.max(abs(ws - p["target_speed"]))),
        "boundary_sup_sample": float(np.max(abs(bs - exact_b))),
        "sampled_flux_residual_max": float(np.max(abs(residual_j))),
        "sampled_velocity_residual_max": float(np.max(abs(residual_w))),
        "gauss_rule_difference_max": float(np.max(abs(rhs - rhs48))),
        "minimum_flux": float(j.min()), "maximum_flux": float(j.max()),
        "flux_integral": float(np.trapezoid(j, t)), "absolute_flux_integral": absolute_rate_integral(t, j),
        "maximum_velocity": float(np.max(abs(w))), **density,
    }
    scalar_checks = [{"name": name, "stored": row[name], "recomputed": value,
                      "maximum_absolute_difference": abs(value - row[name]),
                      "passed": abs(value - row[name]) <= gate} for name, value in scalars.items()]
    flagged = [item for item in nodes if not item["solver_success_flag"]]
    return {
        "intervals": n, "input_files": [identity(row_path), identity(array_path)], "nodes": nodes,
        "all_node_residuals_passed": all(item["equation_gate_passed"] for item in nodes),
        "maximum_recomputed_residual": max(max(abs(v) for v in item["recomputed_residual"]) for item in nodes),
        "maximum_node_difference_from_stored": max(item["maximum_difference"] for item in nodes),
        "false_flag_nodes": [item["node"] for item in flagged],
        "false_flags_all_residuals_passed": all(item["equation_gate_passed"] for item in flagged),
        "false_flag_maximum_recomputed_residual": max((max(abs(v) for v in item["recomputed_residual"]) for item in flagged), default=0.0),
        "array_checks": array_checks, "scalar_checks": scalar_checks,
        "all_saved_diagnostics_consistent": all(item["passed"] for item in [*array_checks, *scalar_checks]),
        "minimum_density_queries": scalars["minimum_density_queries"],
        "mass_balance_defect": scalars["mass_balance_defect"],
        "scientific_grid_solves": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--expect-manifest-sha256", required=True)
    parser.add_argument("--completion", type=Path, required=True)
    parser.add_argument("--expect-summary-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    cfg, contract, runtime = verify(args.freeze.resolve(), args.expect_manifest_sha256)
    summary_path = args.completion / "COMPLETION_SUMMARY.json"
    if identity(summary_path)["sha256"] != args.expect_summary_sha256:
        raise ValueError("Completion summary identity differs")
    summary = json.loads(summary_path.read_text())
    for source in summary["grid_sources"]:
        check_items([source["json"], source["npz"]])
    records = [review_grid(ROOT / contract["prior_output_directory"], n, cfg) for n in (128, 256)]
    records.append(review_grid(args.completion, 512, cfg))
    verify(args.freeze.resolve(), args.expect_manifest_sha256)
    report = {
        "schema": "hcsn.coupled.completed-panel-raw-review.v2",
        "source": identity(Path(__file__)), "summary": identity(summary_path),
        "manifest_sha256": args.expect_manifest_sha256, "runtime": runtime,
        "nodes_recomputed": sum(row["intervals"] for row in records), "new_grid_solves": 0,
        "grids": records, "all_node_residuals_passed": all(row["all_node_residuals_passed"] for row in records),
        "all_saved_diagnostics_consistent": all(row["all_saved_diagnostics_consistent"] for row in records),
        "arithmetic_consistency_absolute_tolerance": cfg["acceptance"]["node_equation_residual_absolute"],
        "review_elapsed_seconds": time.perf_counter() - started,
        "review_max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "limits": ["No solve or SciPy nonlinear root call: all inputs are saved arrays.",
                   "Reevaluates frozen node equations and 24/48 sample rules, and reconstructs density and mass from saved nodes.",
                   "Independence is from stored residual/scalar claims; mathematical formulas are reused unchanged.",
                   "Does not validate interval enclosures or a continuous residual supremum.",
                   "Original timeout, local V1 gate=false and fenced historical remote unknown remain unchanged."],
    }
    dump(args.output, report)
    print(json.dumps({key: report[key] for key in ("nodes_recomputed", "new_grid_solves",
                     "all_node_residuals_passed", "all_saved_diagnostics_consistent", "review_elapsed_seconds")}, indent=2))


if __name__ == "__main__":
    main()
