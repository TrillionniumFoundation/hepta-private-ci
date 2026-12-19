"""Complete only the missing N512 under a predeclared single-thread environment.

The prior run remains timed_out. N128/N256 are read by exact frozen file hashes.
The original mathematical modules, 24/48 rules and numerical gates do not change.
"""
import argparse
import ctypes
import hashlib
import json
import math
import os
import platform
import re
import time
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_ENTERED = time.perf_counter()
import numpy as np
import scipy

from coupled_renewal import affine_flux, boundary_at, controller, history_rhs, solve, stability_constants
from qualify_coupled_renewal import absolute_rate_integral, density_record
from qualify_coupled_remote import verify as verify_prior_source

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
THREAD_VARIABLES = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                    "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
PRIOR_MANIFEST = "08e3c5a5cc4a0040fe2a141b67a2741f06b7ca3f4a0851319b61c15799213053"


def dump(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def identity(path):
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def runtime_observation():
    paths = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/") and "openblas" in Path(fields[5]).name.lower():
            paths.add(fields[5])
    libraries = []
    for name in sorted(paths):
        path = Path(name)
        library = ctypes.CDLL(name)
        row = {"name": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for prefix in ("", "scipy_"):
            for suffix in ("", "64_", "_64"):
                symbol = prefix+"openblas_get_num_threads"+suffix
                try:
                    getter = getattr(library, symbol)
                except AttributeError:
                    continue
                getter.argtypes, getter.restype = [], ctypes.c_int
                row["getter"], row["num_threads"] = symbol, getter()
                break
            if "num_threads" in row:
                break
        libraries.append(row)
    threads = None
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("Threads:"):
            threads = int(line.split()[1])
    executable = Path(os.path.realpath(os.sys.executable))
    return {"python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "machine": platform.machine(),
            "python_executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
            "thread_environment": {name: os.environ.get(name) for name in THREAD_VARIABLES},
            "openblas_libraries": libraries, "process_threads_after_full_import": threads,
            "scope": "Full frozen numerical imports; native read-only get_num_threads observations."}


def enforce_runtime(contract):
    actual = runtime_observation()
    if any(actual["thread_environment"][name] != "1" for name in THREAD_VARIABLES):
        raise ValueError("Declared single-thread environment differs")
    required = contract["required_runtime"]
    for key in ("python", "numpy", "scipy", "machine", "python_executable_sha256"):
        if actual[key] != required[key]:
            raise ValueError("Numerical runtime identity differs")
    libraries = actual["openblas_libraries"]
    if not libraries or any(row.get("num_threads") != 1 for row in libraries):
        raise ValueError("Native BLAS getter is not exactly one")
    identities = [{"name": row["name"], "sha256": row["sha256"]} for row in libraries]
    if identities != required["openblas_library_identities"]:
        raise ValueError("Loaded BLAS library identity changed")
    return actual


def verify_completion(freeze, expected):
    if identity(freeze/"manifest.json")["sha256"] != expected:
        raise ValueError("Published completion manifest differs")
    manifest = json.loads((freeze/"manifest.json").read_text())
    for item in [manifest["protocol"], *manifest["files"]]:
        path = ROOT/item["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("Frozen input escaped the isolated root")
        if identity(path) != item:
            raise ValueError("Frozen input bytes changed: "+item["path"])
    contract = json.loads((freeze/"completion_contract.json").read_text())
    cfg = verify_prior_source(HERE/"coupled_remote_git_v2", PRIOR_MANIFEST)
    if json.loads((freeze/"protocol.json").read_text()) != cfg:
        raise ValueError("Original scientific protocol changed")
    if contract["new_grid"] != 512 or contract["prior_completed_grids"] != [128, 256]:
        raise ValueError("Missing-grid completion scope changed")
    if contract["prior_manifest_sha256"] != PRIOR_MANIFEST:
        raise ValueError("Prior run identity differs")
    for item in contract["fixed_prior_files"]:
        if identity(ROOT/item["path"]) != item:
            raise ValueError("Prior original result bytes changed")
    original_folder = ROOT/contract["prior_output_directory"]
    if (original_folder/"summary.json").exists():
        raise ValueError("Prior run now has a summary; frozen missing-grid premise changed")
    if (original_folder/"negative_flux_feedback_512.npz").exists() or (original_folder/"negative_flux_feedback_512.json").exists():
        raise ValueError("Prior N512 output exists; do not duplicate an existing grid")
    reproduction = json.loads((original_folder/"reproduction_check.json").read_text())
    if reproduction["passed"] is not True:
        raise ValueError("Prior N128 scalar reproduction did not pass")
    runtime = enforce_runtime(contract)
    return cfg, contract, runtime


def observe_final(p, n, cfg, output, selected):
    if n != 512:
        raise ValueError('Only the missing N512 grid may execute')
    started = time.perf_counter()
    phase_started = started
    stage_seconds = {}
    progress_path = output/"STAGE_PROGRESS.jsonl"
    progress_stream = progress_path.open("x", encoding="utf-8")
    def progress(event, phase, elapsed, seconds=None):
        value = {"event": event, "phase": phase, "elapsed_seconds": elapsed}
        if seconds is not None:
            value["stage_seconds"] = seconds
        progress_stream.write(json.dumps(value, allow_nan=False)+"\n")
        progress_stream.flush()
        os.fsync(progress_stream.fileno())
    def mark(finished, following):
        nonlocal phase_started
        now = time.perf_counter()
        stage_seconds[finished] = now-phase_started
        progress("finished", finished, now-started, now-phase_started)
        phase_started = now
        if following is not None:
            progress("started", following, now-started)
    progress("started", "implicit_solve", 0.0)
    times, j, w, nodes = solve(p, n, cfg["gauss_order"])
    mark("implicit_solve", "queries_and_reference")
    samples = np.unique(np.r_[times, *(times[:-1]+fraction*np.diff(times)
                       for fraction in cfg["interior_cell_fractions"]),
                       np.arange(1, math.ceil(p["horizon"]/p["delay"]))*p["delay"]])
    js, ws = np.interp(samples, times, j), np.interp(samples, times, w)
    bs = boundary_at(samples, times, w, p["b0"])
    truth_j, truth_b = affine_flux(samples, p), p["b0"]+p["target_speed"]*samples
    mark("queries_and_reference", "primary_rhs_rule24")
    rhs = np.array([history_rhs(t, times, j, w, p, cfg["gauss_order"]) for t in samples])
    mark("primary_rhs_rule24", "independent_rhs_rule48")
    rhs_check = np.array([history_rhs(t, times, j, w, p, cfg["independent_rule_order"]) for t in samples])
    mark("independent_rhs_rule48", "density_and_mass_reconstruction")
    residual_j, residual_w = js-rhs_check, ws-controller(samples, bs, js, p)
    arrays, density = density_record(p, times, j, w)
    mark("density_and_mass_reconstruction", "diagnostics_and_npz_write")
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
    mark("diagnostics_and_npz_write", "row_construction")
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
    mark("row_construction", "row_json_write")
    row["stage_seconds_before_row_write"] = dict(stage_seconds)
    dump(output/f"negative_flux_feedback_{n}.json", row)
    mark("row_json_write", None)
    progress_stream.close()
    dump(output/"N512_STAGE_TIMING.json", {"stage_seconds": stage_seconds,
         "grid_elapsed_including_row_write_seconds": time.perf_counter()-started,
         "scope": "New N512 only; no prior grid was reexecuted."})
    return row


def run(freeze, expected, publication, output):
    if not re.fullmatch(r"[0-9a-f]{40}", publication):
        raise ValueError("Exact published completion commit is required")
    cfg, contract, runtime = verify_completion(freeze, expected)
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    dump(output/"execution_start.json", {"manifest_sha256": expected, "publication_commit": publication,
         "started_at_utc": datetime.now(timezone.utc).isoformat(), "runtime": runtime,
         "new_grid": 512, "prior_grids_reexecuted": 0, "prior_run_status": "timed_out",
         "prior_manifest_sha256": PRIOR_MANIFEST, "original_offline_npz_available": False})
    p, domain = cfg["parameters"], cfg["stability_domain"]
    constants = [stability_constants(p, domain["maximum_absolute_rate"],
        domain["maximum_absolute_rate_integral"], weight, domain["rate_lower"])
        for weight in domain["weight_search"]]
    admissible = [row for row in constants if row["block_contraction"] < domain["target_block_contraction"]]
    selected = admissible[0] if admissible else None
    old = ROOT/contract["prior_output_directory"]
    prior_rows = [json.loads((old/f"negative_flux_feedback_{n}.json").read_text()) for n in (128, 256)]
    if [row["intervals"] for row in prior_rows] != [128, 256]:
        raise ValueError("Prior row grid identities differ")
    try:
        new_row = observe_final(p, 512, cfg, output, selected)
        records = [*prior_rows, new_row]
        orders = {name: [math.log(left[name]/right[name], 2)
                         for left, right in zip(records[:-1], records[1:])]
                  for name in cfg["acceptance"]["error_order_channels"]}
        gate = cfg["acceptance"]
        passed = (all(values[-1] >= gate["last_error_order_minimum"] for values in orders.values())
            and all(row["gauss_rule_difference_max"] <= gate["gauss_rule_difference_absolute"]
                    and row["minimum_flux"] >= -gate["negative_flux_tolerance"]
                    and row["candidate_domain_checked"] for row in records))
        verify_completion(freeze, expected)
        sources = []
        for n in (128, 256):
            sources.append({"intervals": n, "origin": "original_timed_out_run_completed_grid",
                "publication_commit": contract["prior_publication_commit"],
                "manifest_sha256": PRIOR_MANIFEST,
                "json": identity(old/f"negative_flux_feedback_{n}.json"),
                "npz": identity(old/f"negative_flux_feedback_{n}.npz")})
        sources.append({"intervals": 512, "origin": "new_singlethread_missing_grid_completion",
            "publication_commit": publication, "manifest_sha256": expected,
            "json": identity(output/"negative_flux_feedback_512.json"),
            "npz": identity(output/"negative_flux_feedback_512.npz")})
        costs = {"prior_original_local_eight_grid_recorded_seconds": 6.71117169399804,
                 "prior_timed_out_budget_seconds": 600,
                 "prior_controller_admission_to_terminal_receipt_seconds": contract["prior_controller_span_seconds"],
                 "prior_completed_grid_recorded_seconds": sum(row["elapsed_seconds"] for row in prior_rows),
                 "prior_completed_grid_time_is_inside_prior_timeout": True,
                 "new_grid_recorded_seconds": new_row["elapsed_seconds"],
                 "new_completion_elapsed_since_validation_seconds": time.perf_counter()-start,
                 "new_script_elapsed_seconds": time.perf_counter()-SCRIPT_ENTERED,
                 "unknown_prior_stage_costs": "Earlier launch_unknown static jobs have no measured execution cost.",
                 "scope": "All attempted-science costs retained. Controller spans, per-grid timers and startup have distinct scopes; no training-speed comparison."}
        report = {"schema": "hcsn.coupled.missing-grid-completion-result.v1", "status": "complete",
            "combined_panel_passed": bool(passed), "records": records, "observed_orders": orders,
            "grid_sources": sources, "parameters": p, "original_scientific_protocol": cfg,
            "completion_manifest_sha256": expected, "completion_publication_commit": publication,
            "prior_run_status": "timed_out", "prior_run_relabelled_complete": False,
            "original_local_v1_gate_passed": False, "new_scientific_grid_executions": 1,
            "prior_grids_reexecuted": 0, "runtime_after": runtime_observation(),
            "stability_constant_search": constants, "selected_stability_constants": selected,
            "costs": costs, "limits": contract["limits"]}
        dump(output/"COMPLETION_SUMMARY.json", report)
        return {"status": "complete", "combined_panel_passed": bool(passed),
                "observed_orders": orders, "new_scientific_grid_executions": 1,
                "prior_grids_reexecuted": 0, "prior_run_status": "timed_out", "costs": costs}
    except Exception as error:
        dump(output/"failure.json", {"status": "failed", "exception_type": type(error).__name__,
             "exception": str(error), "manifest_sha256": expected, "publication_commit": publication,
             "only_grid_admitted": 512, "prior_grids_reexecuted": 0,
             "prior_run_status": "timed_out", "new_partial_outputs_retained": True,
             "elapsed_since_validation_seconds": time.perf_counter()-start})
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
