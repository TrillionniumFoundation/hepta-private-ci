"""Frozen cross-host N128 reproduction and fixed N256/N512 refinement.

The original scientific modules and their global protocol remain unchanged.
Historical scalar observations are checked; inaccessible original arrays are
neither reconstructed nor represented as recovered evidence.
"""

import argparse
import hashlib
import json
import math
import platform
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy

from coupled_renewal import affine_flux, boundary_at, controller, history_rhs, solve, stability_constants
from qualify_coupled_renewal import PROTOCOL as LEGACY_PROTOCOL
from qualify_coupled_renewal import absolute_rate_integral, density_record

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def dump(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def identity(path):
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def environment():
    space = shutil.disk_usage(ROOT)
    return {"python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "machine": platform.machine(),
            "free_bytes": space.free}


def verify(freeze, expected):
    if identity(freeze/"manifest.json")["sha256"] != expected:
        raise ValueError("Published remote manifest identity differs")
    manifest = json.loads((freeze/"manifest.json").read_text())
    for item in [manifest["protocol"], *manifest["files"]]:
        path = ROOT/item["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("Frozen input left the isolated source root")
        if identity(path) != item:
            raise ValueError("Frozen input changed: "+item["path"])
    protocol = json.loads((freeze/"protocol.json").read_text())
    old_path = HERE/"coupled_renewal_results/qualification_v2/protocol.json"
    original = json.loads(old_path.read_text())
    if original != LEGACY_PROTOCOL or protocol["parameters"] != original["cases"][1]:
        raise ValueError("Original protocol or negative-case parameters changed")
    for name in ("gauss_order", "independent_rule_order", "interior_cell_fractions",
                 "density_queries", "stability_domain", "acceptance"):
        if protocol[name] != original[name]:
            raise ValueError("Original numerical contract changed: "+name)
    old_manifest = HERE/"coupled_renewal_results/qualification_v2/manifest.json"
    if identity(old_manifest)["sha256"] != protocol["original_source_manifest_sha256"]:
        raise ValueError("Original source freeze changed")
    if protocol["grids"] != [128, 256, 512] or not protocol["reproduction"]["never_replace_original_gate"]:
        raise ValueError("Cross-host reproduction and refinement scope changed")
    actual = environment()
    if any(actual[key] != value for key, value in protocol["required_environment"].items()):
        raise ValueError("Remote numerical environment differs from its frozen identity")
    if actual["free_bytes"] < protocol["execution_limits"]["minimum_free_bytes"]:
        raise OSError("Insufficient free space for the bounded result panel")
    return protocol


def observe(p, n, cfg, output, selected):
    started = time.perf_counter()
    times, j, w, nodes = solve(p, n, cfg["gauss_order"])
    samples = np.unique(np.r_[times, *(times[:-1]+fraction*np.diff(times)
                       for fraction in cfg["interior_cell_fractions"]),
                       np.arange(1, math.ceil(p["horizon"]/p["delay"]))*p["delay"]])
    js, ws = np.interp(samples, times, j), np.interp(samples, times, w)
    bs = boundary_at(samples, times, w, p["b0"])
    truth_j, truth_b = affine_flux(samples, p), p["b0"]+p["target_speed"]*samples
    rhs = np.array([history_rhs(t, times, j, w, p, cfg["gauss_order"]) for t in samples])
    rhs_check = np.array([history_rhs(t, times, j, w, p, cfg["independent_rule_order"]) for t in samples])
    residual_j, residual_w = js-rhs_check, ws-controller(samples, bs, js, p)
    arrays, density = density_record(p, times, j, w)
    truth_nodes = truth_j[np.searchsorted(samples, times)]
    truth_interpolated = np.interp(samples, times, truth_nodes)
    peak = int(np.argmax(abs(js-truth_j)))
    density_peak = int(np.argmax(abs(arrays["density_actual"]-arrays["density_reference"])))
    arrays.update({"times": times, "flux_nodes": j, "velocity_nodes": w,
                   "sample_times": samples, "flux_sample": js, "velocity_sample": ws,
                   "boundary_sample": bs, "reference_flux": truth_j, "reference_boundary": truth_b,
                   "sampled_flux_residual": residual_j, "sampled_velocity_residual": residual_w,
                   "rhs_primary_rule": rhs, "rhs_check_rule": rhs_check,
                   "exact_node_flux_interpolation": truth_interpolated})
    np.savez_compressed(output/f"negative_flux_feedback_{n}.npz", **arrays)
    h = p["horizon"]/n
    row = {"intervals": n, "h": h,
           "flux_sup_sample": float(np.max(abs(js-truth_j))),
           "velocity_sup_sample": float(np.max(abs(ws-p["target_speed"]))),
           "boundary_sup_sample": float(np.max(abs(bs-truth_b))),
           "sampled_flux_residual_max": float(np.max(abs(residual_j))),
           "sampled_velocity_residual_max": float(np.max(abs(residual_w))),
           "gauss_rule_difference_max": float(np.max(abs(rhs-rhs_check))),
           "minimum_flux": float(j.min()), "maximum_flux": float(j.max()),
           "flux_integral": float(np.trapezoid(j, times)),
           "absolute_flux_integral": absolute_rate_integral(times, j),
           "maximum_velocity": float(max(abs(w))), "nodes": nodes, **density,
           "elapsed_seconds": time.perf_counter()-started,
           "continuous_residual_sup_certified": False,
           "diagnostics": {"delay_grid_fraction": p["delay"]/h-math.floor(p["delay"]/h),
               "flux_node_error_max": float(np.max(abs(j-truth_nodes))),
               "exact_flux_interpolation_error_max": float(np.max(abs(truth_interpolated-truth_j))),
               "flux_peak_time": float(samples[peak]),
               "peak_precedes_first_reset": bool(samples[peak] < p["delay"]),
               "interpolation_component_at_peak": float(truth_interpolated[peak]-truth_j[peak]),
               "numerical_node_component_at_peak": float(js[peak]-truth_interpolated[peak]),
               "density_peak_relative_position": float(arrays["density_positions_absolute"][density_peak]-p["b0"]-p["target_speed"]*p["horizon"])}}
    domain = cfg["stability_domain"]
    row["candidate_domain_checked"] = bool(row["maximum_flux"] <= domain["maximum_absolute_rate"]
        and row["minimum_flux"] >= domain["rate_lower"]
        and row["absolute_flux_integral"] <= domain["maximum_absolute_rate_integral"]
        and row["maximum_velocity"] <= p["speed_limit"]+1e-12)
    row["sufficient_contraction_mesh_condition"] = bool(selected is not None and h < selected["sufficient_mesh_width"])
    row["diagnostics"]["errors_over_h_squared"] = {key: row[key]/(h*h) for key in cfg["acceptance"]["error_order_channels"]}
    dump(output/f"negative_flux_feedback_{n}.json", row)
    return row


def reproduction(row, specification):
    checks = []
    for key, expected in specification["expected_scalars"].items():
        tolerance = specification["absolute_tolerance"]+specification["relative_tolerance"]*abs(expected)
        checks.append({"name": key, "expected_observed_scalar": expected, "actual": row[key],
                       "absolute_difference": abs(row[key]-expected), "tolerance": tolerance,
                       "passed": bool(abs(row[key]-expected) <= tolerance)})
    return {"schema": "hcsn.coupled.cross-host-scalar-reproduction.v1",
            "passed": all(item["passed"] for item in checks), "checks": checks,
            "scope": "Agreement with scalar outputs observed before local environment loss; no original NPZ byte comparison."}


def run(freeze, expected, publication, output):
    if not re.fullmatch(r"[0-9a-f]{40}", publication):
        raise ValueError("Exact published source commit required")
    cfg = verify(freeze, expected)
    output.mkdir(parents=True, exist_ok=False)
    dump(output/"execution_start.json", {"manifest_sha256": expected, "publication_commit": publication,
         "started_at_utc": datetime.now(timezone.utc).isoformat(), "environment": environment(),
         "scope": cfg["scope"], "grids": cfg["grids"], "new_n128_reproduction": True,
         "original_npz_available": False, "old_failed_qualification_unchanged": True})
    p, domain = cfg["parameters"], cfg["stability_domain"]
    constants = [stability_constants(p, domain["maximum_absolute_rate"],
        domain["maximum_absolute_rate_integral"], weight, domain["rate_lower"]) for weight in domain["weight_search"]]
    acceptable = [item for item in constants if item["block_contraction"] < domain["target_block_contraction"]]
    selected = acceptable[0] if acceptable else None
    rows = []
    check = None
    try:
        for n in cfg["grids"]:
            rows.append(observe(p, n, cfg, output, selected))
            if n == cfg["reproduction"]["grid"]:
                check = reproduction(rows[-1], cfg["reproduction"])
                dump(output/"reproduction_check.json", check)
                if not check["passed"]:
                    raise ArithmeticError("Known N128 scalar reproduction failed; no finer grids were executed")
        orders = {name: [math.log(a[name]/b[name], 2) for a, b in zip(rows[:-1], rows[1:])]
                  for name in cfg["acceptance"]["error_order_channels"]}
        gate = cfg["acceptance"]
        passed = (all(value[-1] >= gate["last_error_order_minimum"] for value in orders.values())
            and all(row["gauss_rule_difference_max"] <= gate["gauss_rule_difference_absolute"]
                    and row["minimum_flux"] >= -gate["negative_flux_tolerance"]
                    and row["candidate_domain_checked"] for row in rows))
        verify(freeze, expected)
        summary = {"status": "complete", "manifest_sha256": expected, "publication_commit": publication,
                   "passed": bool(passed), "parameters": p, "records": rows, "observed_orders": orders,
                   "reproduction_check": check, "original_qualification_gate_passed": False,
                   "original_npz_available": False, "new_grid_count": len(rows),
                   "frozen_sources_unchanged_after": True, "stability_constant_search": constants,
                   "selected_stability_constants": selected, "scope": cfg["scope"], "limits": cfg["limits"],
                   "recorded_grid_elapsed_seconds_sum": sum(row["elapsed_seconds"] for row in rows)}
        dump(output/"summary.json", summary)
        return {"status": "complete", "passed": bool(passed), "reproduction_passed": check["passed"],
                "orders": orders, "recorded_grid_elapsed_seconds_sum": summary["recorded_grid_elapsed_seconds_sum"]}
    except Exception as error:
        dump(output/"failure.json", {"status": "failed", "manifest_sha256": expected, "publication_commit": publication,
             "exception_type": type(error).__name__, "exception": str(error),
             "completed_grids": [row["intervals"] for row in rows], "partial_outputs_retained": True,
             "original_failed_qualification_unchanged": True})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--expect-manifest-sha256", required=True)
    parser.add_argument("--publication-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.freeze.resolve(), args.expect_manifest_sha256,
                 args.publication_commit, args.output.resolve())
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
