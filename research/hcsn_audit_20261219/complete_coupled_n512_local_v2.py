"""One missing N512 grid in an independently frozen local runtime.

All numerical routines are imported unchanged from the published completion V1.
The original N128/N256 files are inputs, never recomputed by this program.
"""
import argparse
import json
import math
import os
import re
import resource
import time
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_ENTERED = time.perf_counter()
from complete_coupled_n512 import (
    HERE, ROOT, dump, enforce_runtime, identity, observe_final,
    runtime_observation, stability_constants,
)

OLD_MANIFEST = "6709bfaf1a34a2fef4bfe783214fb7d4b776fe3400584ec707aa7779d4c7a416"
OLD_FREEZE = HERE / "coupled_n512_completion_v1"
NUMERICAL_KEYS = (
    "parameters", "gauss_order", "independent_rule_order", "interior_cell_fractions",
    "density_queries", "stability_domain", "acceptance",
)


def check_items(items):
    for item in items:
        path = ROOT / item["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("Frozen input escaped the isolated root")
        if identity(path) != item:
            raise ValueError("Frozen input identity differs: " + item["path"])


def verify_historical_inputs():
    if identity(OLD_FREEZE / "manifest.json")["sha256"] != OLD_MANIFEST:
        raise ValueError("Historical completion manifest changed")
    old = json.loads((OLD_FREEZE / "manifest.json").read_text())
    check_items([old["protocol"], *old["files"]])
    return json.loads((OLD_FREEZE / "protocol.json").read_text())


def enforce_local_resources(contract):
    actual = enforce_runtime(contract)
    affinity = sorted(os.sched_getaffinity(0))
    limits = list(resource.getrlimit(resource.RLIMIT_AS))
    required = contract["execution_limits"]
    if affinity != required["cpu_affinity"]:
        raise ValueError("Declared one-CPU affinity differs")
    if limits != [required["address_space_limit_bytes"]] * 2:
        raise ValueError("Declared address-space limit differs")
    if actual["process_threads_after_full_import"] != 1:
        raise ValueError("Full imported process is not single-threaded")
    return {**actual, "cpu_affinity": affinity, "address_space_limit_bytes": limits,
            "observed_max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def verify(freeze, expected):
    if identity(freeze / "manifest.json")["sha256"] != expected:
        raise ValueError("Published local V2 manifest differs")
    manifest = json.loads((freeze / "manifest.json").read_text())
    check_items([manifest["protocol"], *manifest["files"]])
    cfg = verify_historical_inputs()
    contract = json.loads((freeze / "protocol_v2.json").read_text())
    if contract["numerical_protocol"] != {key: cfg[key] for key in NUMERICAL_KEYS}:
        raise ValueError("Historical mathematical parameters, queries or gates changed")
    if contract["new_grids"] != [512] or contract["prior_completed_grids"] != [128, 256]:
        raise ValueError("Missing-grid scope changed")
    if contract["historical_manifest_sha256"] != OLD_MANIFEST:
        raise ValueError("Historical source identity differs")
    check_items(contract["fixed_prior_files"])
    prior = ROOT / contract["prior_output_directory"]
    if any((prior / name).exists() for name in (
        "summary.json", "negative_flux_feedback_512.json", "negative_flux_feedback_512.npz"
    )):
        raise ValueError("The frozen prior missing-grid premise changed")
    if json.loads((prior / "reproduction_check.json").read_text())["passed"] is not True:
        raise ValueError("Prior N128 reproduction did not pass")
    return cfg, contract, enforce_local_resources(contract)


def run(freeze, expected, publication, output):
    if not re.fullmatch(r"[0-9a-f]{40}", publication):
        raise ValueError("Exact published local V2 commit is required")
    cfg, contract, runtime = verify(freeze, expected)
    if output != (ROOT / contract["output_directory"]).resolve():
        raise ValueError("Only the frozen create-only output directory is admitted")
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    dump(output / "execution_start.json", {
        "schema": "hcsn.coupled.local-n512-execution-start.v2",
        "manifest_sha256": expected, "publication_commit": publication,
        "started_at_utc": datetime.now(timezone.utc).isoformat(), "runtime": runtime,
        "new_grids": [512], "prior_grids_reexecuted": 0,
        "prior_run_status": "timed_out", "remote_unknown_history": contract["remote_unknown_history"],
        "original_offline_npz_available": False,
    })
    try:
        p, domain = cfg["parameters"], cfg["stability_domain"]
        constants = [stability_constants(
            p, domain["maximum_absolute_rate"], domain["maximum_absolute_rate_integral"],
            weight, domain["rate_lower"],
        ) for weight in domain["weight_search"]]
        admissible = [row for row in constants
                      if row["block_contraction"] < domain["target_block_contraction"]]
        selected = admissible[0] if admissible else None
        prior = ROOT / contract["prior_output_directory"]
        prior_rows = [json.loads((prior / f"negative_flux_feedback_{n}.json").read_text())
                      for n in (128, 256)]
        if [row["intervals"] for row in prior_rows] != [128, 256]:
            raise ValueError("Prior grid row identities differ")
        new_row = observe_final(p, 512, cfg, output, selected)
        records = [*prior_rows, new_row]
        orders = {name: [math.log(left[name] / right[name], 2)
                        for left, right in zip(records[:-1], records[1:])]
                  for name in cfg["acceptance"]["error_order_channels"]}
        gate = cfg["acceptance"]
        passed = (all(values[-1] >= gate["last_error_order_minimum"] for values in orders.values())
                  and all(row["gauss_rule_difference_max"] <= gate["gauss_rule_difference_absolute"]
                          and row["minimum_flux"] >= -gate["negative_flux_tolerance"]
                          and row["candidate_domain_checked"] for row in records))
        _, _, runtime_after = verify(freeze, expected)
        sources = [{"intervals": n, "origin": "completed_grid_in_original_timed_out_run",
                    "source_publication_commit": contract["prior_publication_commit"],
                    "manifest_sha256": contract["prior_manifest_sha256"],
                    "runtime": contract["prior_runtime"],
                    "json": identity(prior / f"negative_flux_feedback_{n}.json"),
                    "npz": identity(prior / f"negative_flux_feedback_{n}.npz")}
                   for n in (128, 256)]
        sources.append({"intervals": 512, "origin": "independent_local_runtime_v2_missing_grid",
                        "source_publication_commit": publication, "manifest_sha256": expected,
                        "runtime": runtime, "json": identity(output / "negative_flux_feedback_512.json"),
                        "npz": identity(output / "negative_flux_feedback_512.npz")})
        costs = {
            "prior_original_local_eight_grid_recorded_seconds": 6.71117169399804,
            "prior_timed_out_budget_seconds": 600,
            "prior_controller_admission_to_terminal_receipt_seconds": 605.399,
            "prior_completed_grid_recorded_seconds": sum(row["elapsed_seconds"] for row in prior_rows),
            "prior_completed_grid_time_is_inside_prior_timeout": True,
            "fenced_remote_n512_historical_cost_seconds": None,
            "fenced_remote_n512_historical_cost_status": "unknown, not zero",
            "earlier_unknown_static_preparation_cost_seconds": None,
            "new_grid_recorded_seconds": new_row["elapsed_seconds"],
            "new_completion_elapsed_since_validation_seconds": time.perf_counter() - started,
            "new_script_elapsed_seconds": time.perf_counter() - SCRIPT_ENTERED,
            "scope": "Distinct controller and per-grid scopes; retained failed and unknown costs; no training-speed comparison.",
        }
        report = {
            "schema": "hcsn.coupled.local-missing-grid-completion-result.v2", "status": "complete",
            "combined_panel_passed": bool(passed), "records": records, "observed_orders": orders,
            "grid_sources": sources, "parameters": p,
            "numerical_protocol": contract["numerical_protocol"],
            "historical_protocol_environment_is_not_the_local_runtime": True,
            "completion_manifest_sha256": expected, "completion_publication_commit": publication,
            "prior_run_status": "timed_out", "prior_run_relabelled_complete": False,
            "original_local_v1_gate_passed": False,
            "remote_unknown_history": contract["remote_unknown_history"],
            "new_scientific_grid_executions": 1, "prior_grids_reexecuted": 0,
            "runtime_after": runtime_after, "stability_constant_search": constants,
            "selected_stability_constants": selected, "costs": costs,
            "all_node_independent_review_pending": True, "limits": contract["limits"],
        }
        dump(output / "COMPLETION_SUMMARY.json", report)
        return {key: report[key] for key in (
            "status", "combined_panel_passed", "observed_orders", "new_scientific_grid_executions",
            "prior_grids_reexecuted", "prior_run_status", "costs",
        )}
    except Exception as error:
        dump(output / "failure.json", {
            "status": "failed", "exception_type": type(error).__name__, "exception": str(error),
            "manifest_sha256": expected, "publication_commit": publication,
            "only_grid_admitted": 512, "prior_grids_reexecuted": 0,
            "prior_run_status": "timed_out", "new_partial_outputs_retained": True,
            "elapsed_since_validation_seconds": time.perf_counter() - started,
        })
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
