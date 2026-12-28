"""Source-preserved integration checks for event-only W editing.

No cases are sampled on import. Qualification calls run() only after validating
its publication receipt and creating its complete new seed list.
"""

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import traceback

import numpy as np
import scipy

from case_factory import generate, serializable
from dynamic_edit import EditRejected, edit, maximum, modules, reconstruct


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OWN_FILES = ("dynamic_edit.py", "case_factory.py", "run_development.py", "run_qualification.py",
             "THEORY_ZH.md", "DEVELOPMENT_PROTOCOL.json", "QUALIFICATION_PROTOCOL.json")
DEPENDENCIES = (
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/qvi_dynamic.py",
    "research/hcsn_boundary_only_20261219/qvi_boundary_layer.py",
    "research/hcsn_boundary_only_20261219/constrained_edit_v2/row_projection.py",
    "research/hcsn_audit_20261219/causal_population_completion_v1/population_flow.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py")


def source_files():
    paths = [HERE / name for name in OWN_FILES] + [REPO / name for name in DEPENDENCIES]
    return {str(path.relative_to(REPO)): path for path in paths}


def hashes():
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in source_files().items()}


def write(path, value):
    path.write_text(json.dumps(serializable(value), ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def canonical(value):
    return json.dumps(serializable(value), ensure_ascii=False, sort_keys=True, allow_nan=False)


def verify_case(case, result, provenance, protocol, unmutated):
    gates = {"input_not_mutated": unmutated,
             "expected_acceptance": result["accepted"] == case["expected_accepted"],
             "no_unexpected_exception": "unexpected_exception" not in result,
             "zero_bp_steps": result.get("counts", {}).get("bp_steps", 0) == 0}
    if not case["expected_accepted"]:
        expected_code = protocol["expected_rejection_codes"][case["name"]]
        gates["expected_rejection_code"] = result.get("rejection_code") == expected_code
    if result["accepted"]:
        request, old, new = case["request"], result["original"], result["candidate_config"]
        mask = np.asarray(result["editable_mask"], dtype=bool)
        gates["frozen_W_exact_bits"] = np.array_equal(old["W"][~mask].view(np.uint64), new["W"][~mask].view(np.uint64))
        gates["canonical_non_W_unchanged"] = canonical({k: v for k, v in old.items() if k != "W"}) == canonical({k: v for k, v in new.items() if k != "W"})
        gates["hard_row_l1_budget"] = bool(np.all(np.sum(np.abs(new["W"]), axis=1) <= result["row_l1_budget"]))
        gates["original_affine_residual"] = maximum(result["unscaled_affine_residual"]) <= protocol["limits"]["constraint_tolerance"]
        gates["one_candidate_forward_per_segment"] = result["counts"]["candidate_forward_calls"] == len(request["keep"]) + len(request["targets"])
        gates["one_original_forward_per_kept_segment"] = result["counts"]["original_forward_calls"] == len(request["keep"])
        gates["all_reconstruction_replays"] = all(max(item["errors"].values()) <= protocol["limits"]["replay_tolerance"] for item in result["candidate_replays"])
        gates["old_new_full_trajectory"] = all(max(item.values()) <= protocol["gates"]["old_vs_new_full_trajectory_max_error"] for item in result["retained_old_new_errors"])
        if case["name"] == "affine_minimum_change":
            gates["analytic_projection_match"] = maximum(new["W"][-1, :3] - old["W"][-1, :3] - provenance["unconstrained_delta"]) <= protocol["gates"]["affine_projection_delta_max_error"]
            gates["unconstrained_projection_used"] = result["rows"][-1]["result"]["status"] == "unconstrained_projection_within_budget"
        elif case["name"] == "active_l1_budget":
            gates["active_budget_projection_used"] = result["rows"][-1]["result"]["status"] == "budget_constrained_projection"
            gates["lp_qp_dual_all_counted"] = all(result["counts"][name] >= 1 for name in ("minimum_l1_lp_calls", "qp_calls", "dual_lp_calls"))
        elif case["name"] == "genuine_noop":
            gates["genuine_noop_all_bits"] = np.array_equal(new["W"].view(np.uint64), old["W"].view(np.uint64)) and result["no_op"]
        elif case["name"] == "dynamic_sender_boundary_edit":
            observed = {r["label"]: r for r in provenance["full_observation_generation"]}
            kept, target = observed["dynamic_keep"], observed["dynamic_target"]
            baseline = provenance["dynamic_target_baseline"]
            gates["moving_sender_boundaries"] = np.ptp(kept["b"][:, 0]) >= protocol["gates"]["dynamic_sender_boundary_minimum_span"]
            gates["causal_first_two_events_preserved"] = maximum(target["e"][:2] - baseline["e"][:2]) <= protocol["gates"]["causal_first_two_event_tolerance"]
            gates["delayed_target_event_change"] = maximum(target["e"][2:] - baseline["e"][2:]) >= protocol["gates"]["dynamic_target_minimum_event_effect"]
            gates["identified_target_row_rank_three"] = result["rows"][-1]["result"]["numerical_rank"] == 3
            gates["feasible_teacher_match_from_events"] = maximum(new["W"] - provenance["dynamic_teacher_generation_only"]["W"]) <= protocol["limits"]["replay_tolerance"]
    return {name: bool(value) for name, value in gates.items()}


def run(out, mode, seeds, authorization=None):
    started = time.perf_counter()
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "DEVELOPMENT_PROTOCOL.json").read_text())
    before = hashes()
    for name, path in source_files().items():
        destination = out / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        if path.suffix == ".py":
            compile(path.read_text(), str(path), "exec")
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, text=True, capture_output=True, check=False)
    seal = {"schema": "hcsn.dynamic-event-edit.run.v1", "classification": mode,
        "sealed_before_generation_utc": datetime.now(timezone.utc).isoformat(),
        "seeds": seeds, "source_sha256": before, "git_HEAD_at_start": git.stdout.strip(),
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "platform": platform.platform(), "publication_receipt": authorization,
        "static_compile_passed": True}
    write(out / "seal.json", seal)
    write(out / "run_status.json", {"phase": "sources_and_all_seeds_sealed_before_generation"})
    summary = {"classification": mode, "seed_count": len(seeds), "families": [], "cases": [],
               "editing_counts": {}, "generation_counts": {}, "shadow_reconstruction_counts": {},
               "all_passed": False}
    for family_index, seed in enumerate(seeds):
        directory = out / ("family_%03d" % family_index)
        directory.mkdir()
        generation_started = time.perf_counter()
        try:
            cases, provenance = generate(seed)
        except Exception as error:
            failed = {"seed": seed, "generation_failed": True, "reason": str(error),
                      "traceback": traceback.format_exc(), "wall_seconds": time.perf_counter() - generation_started,
                      "internal_counts": None, "partial_generation_unavailable": True}
            write(directory / "generation_failure.json", failed)
            summary["families"].append(failed)
            continue
        write(directory / "generation_provenance.json", provenance)
        write(directory / "all_requests_before_execution.json", cases)
        family = {"seed": seed, "generation_wall_seconds": provenance["wall_seconds"],
                  "integrity_checks": {}, "case_count": len(cases)}
        family["integrity_checks"]["declared_case_order"] = [c["name"] for c in cases] == protocol["case_names"]
        family["integrity_checks"]["declared_outcome_order"] = [c["expected_accepted"] for c in cases] == protocol["expected_acceptance"]
        target = next(record for record in provenance["full_observation_generation"] if record["label"] == "target")
        family["target_event_effect"] = maximum(target["e"] - provenance["old_target_baseline"]["e"])
        family["integrity_checks"]["nontrivial_target_effect"] = family["target_event_effect"] >= protocol["gates"]["minimum_teacher_target_effect_on_events"]
        for key, value in provenance["counts"].items():
            if value is not None:
                summary["generation_counts"][key] = summary["generation_counts"].get(key, 0) + value
            else:
                summary["generation_counts"][key] = None
        first_result = None
        for index, case in enumerate(cases):
            request = case["request"]
            original_request = canonical(request)
            write(directory / ("request_%02d.json" % index), case)
            try:
                result = edit(**request, **protocol["limits"])
            except EditRejected as error:
                result = {"accepted": False, "rejection_code": error.code, "reason": str(error), **error.diagnostics}
            except Exception as error:
                result = {"accepted": False, "unexpected_exception": type(error).__name__,
                          "reason": str(error), "traceback": traceback.format_exc()}
            write(directory / ("raw_result_%02d.json" % index), result)
            try:
                checks = verify_case(case, result, provenance, protocol, original_request == canonical(request))
            except Exception as error:
                checks = {"verification_completed": False}
                write(directory / ("verification_failure_%02d.json" % index),
                      {"reason": str(error), "traceback": traceback.format_exc()})
            write(directory / ("result_%02d.json" % index), {"case": case["name"], "checks": checks, "result": result})
            record = {"family": family_index, "seed": seed, "case": case["name"],
                      "accepted": result["accepted"], "all_checks_passed": all(checks.values()),
                      "checks": checks, "rejection_code": result.get("rejection_code"),
                      "wall_seconds": result.get("wall_seconds"), "counts": result.get("counts", {})}
            if result["accepted"]:
                record["maximum_candidate_replay_error"] = max(max(item["errors"].values()) for item in result["candidate_replays"])
                record["maximum_retained_old_new_error"] = max((max(item.values()) for item in result["retained_old_new_errors"]), default=0.)
                record["maximum_affine_residual"] = maximum(result["unscaled_affine_residual"])
                record["row_objectives"] = [row["result"].get("primal_objective") for row in result["rows"]]
            summary["cases"].append(record)
            for key, value in result.get("counts", {}).items():
                summary["editing_counts"][key] = summary["editing_counts"].get(key, 0) + value
            if index == 0:
                first_result = result
        shadow = copy.deepcopy(cases[0]["request"]["original"])
        shadow["W"] = np.full_like(shadow["W"], 1024.25)
        shadow_record = cases[0]["request"]["targets"][0]
        write(directory / "shadow_reconstruction_request.json", {"known": shadow, "record": shadow_record})
        shadow_started = time.perf_counter()
        try:
            shadow_result = reconstruct(shadow, shadow_record, **{key: protocol["limits"][key] for key in ("occupancy_floor", "sigmoid_margin")})
            previous = first_result["reconstructions"][len(cases[0]["request"]["keep"])]
            equal = all(np.array_equal(shadow_result[key].view(np.uint64), previous[key].view(np.uint64)) for key in ("x", "b", "I", "rhs", "e"))
            family["integrity_checks"]["unknown_W_erased_exactly"] = equal
            for key, value in shadow_result["counts"].items():
                summary["shadow_reconstruction_counts"][key] = summary["shadow_reconstruction_counts"].get(key, 0) + value
            write(directory / "shadow_reconstruction_result.json", {"result": shadow_result, "exact_bit_equality": equal,
                   "wall_seconds": time.perf_counter() - shadow_started})
        except Exception as error:
            family["integrity_checks"]["unknown_W_erased_exactly"] = False
            write(directory / "shadow_reconstruction_failure.json", {"reason": str(error), "traceback": traceback.format_exc(),
                  "partial": getattr(error, "diagnostics", None), "wall_seconds": time.perf_counter() - shadow_started})
        hidden = copy.deepcopy(shadow_record)
        hidden["x"] = target["x"]
        write(directory / "hidden_state_record_before_call.json", hidden)
        try:
            reconstruct(shadow, hidden)
            hidden_result = {"rejected": False}
        except EditRejected as error:
            hidden_result = {"rejected": True, "code": error.code, "diagnostics": error.diagnostics}
        family["integrity_checks"]["hidden_target_state_rejected"] = hidden_result.get("code") == "invalid_event_record"
        write(directory / "hidden_state_result.json", hidden_result)
        summary["families"].append(family)
        write(out / "progress.json", summary)
    after = hashes()
    summary["source_unchanged"] = before == after
    summary["source_sha256_after"] = after
    summary["all_passed"] = (summary["source_unchanged"]
        and len(summary["cases"]) == len(seeds) * len(protocol["case_names"])
        and all(record["all_checks_passed"] for record in summary["cases"])
        and all(not family.get("generation_failed") and all(family["integrity_checks"].values()) for family in summary["families"]))
    summary["wall_seconds"] = time.perf_counter() - started
    summary["all_expected_case_count"] = len(seeds) * len(protocol["case_names"])
    write(out / "summary.json", summary)
    write(out / "run_status.json", {"phase": "completed", "all_passed": summary["all_passed"]})
    print(json.dumps({key: summary[key] for key in ("classification", "seed_count", "all_passed", "all_expected_case_count", "wall_seconds", "editing_counts", "generation_counts")}, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    declared = json.loads((HERE / "DEVELOPMENT_PROTOCOL.json").read_text())
    result = run(args.out, "development", declared["seeds"])
    raise SystemExit(0 if result["all_passed"] else 1)
