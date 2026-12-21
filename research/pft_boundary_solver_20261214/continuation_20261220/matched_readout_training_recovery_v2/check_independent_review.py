"""Focused synthetic failure/counter checks; never opens saved actual cases."""
from __future__ import annotations

from contextlib import ExitStack, redirect_stdout
import copy
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import run_registered_arrays as worker
import run_registered_study as study
import matched_readout as core
import numpy as np

HERE = Path(__file__).resolve().parent
RECORDS = []
SOURCE_COMMIT, FREEZE_SHA, MANIFEST_SHA = "1" * 40, "2" * 64, "3" * 64
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())


def check(name, passed, **evidence):
    RECORDS.append({"name": name, "passed": bool(passed), **evidence})
    if not passed:
        raise AssertionError(name)


def rejected(fn):
    try:
        fn()
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    raise AssertionError("expected rejection")


def arm_result(case_id, arm):
    digest = hashlib.sha256(case_id.encode()).hexdigest()
    cost = {"svd": 2.0, "lbfgs_shared_svd": 4.0, "lbfgs_native": 6.0}[arm]
    phases = ("backend_initialization", "common_P_nullspace_setup", "target_SVD_used_by_optimizer",
              "optimizer_and_reconstruction", "target_SVD_only_for_comparison_validation",
              "common_numerical_validation", "conditional_solve", "array_computation_including_comparison_validation")
    costs = {key: {"wall_seconds": 0.0, "cpu_seconds": 0.0} for key in phases}
    for key in ("optimizer_and_reconstruction", "conditional_solve", "array_computation_including_comparison_validation"):
        costs[key] = {"wall_seconds": cost, "cpu_seconds": cost / 2}
    criteria = {key: True for key in ("boundary_max_abs_pass", "boundary_relative_frobenius_pass",
        "original_protection_pass", "reference_boundary_max_abs_pass", "reference_boundary_relative_frobenius_pass",
        "reference_original_protection_pass", "update_relative_difference_pass", "energy_relative_difference_pass",
        "objective_gap_pass")}
    return {"schema": "pft.matched-readout-arm.v1", "arm": arm,
            "quality": {"same_boundary_and_minimum_norm_quality": True, "numerical_rank_eligible": True,
                        "candidate_available": True, "algorithm_completed_without_failure": True, "criteria": criteria},
            "algorithm": {"failure": None, "candidate_available": True},
            "input_sha256": {key: digest for key in ("H", "P", "R")},
            "prepared_sha256": {key: digest for key in ("N", "A")},
            "cache_sha256": {key: digest for key in ("left", "B", "singular_values")},
            "costs": costs, "full_pipeline_cost_complete": False, "full_pipeline_speedup": None}


receipts = [{"case_id": case, "arm": arm, "repetition": rep,
             "worker_complete": True, "scientific_success": True, "returncode": 0,
             "worker_result": {"result": arm_result(case, arm)}}
            for case in worker.CASE_LENGTHS for arm in core.ARMS for rep in range(3)]
baseline = study.summarize(receipts)
check("complete_synthetic_27_record_control", baseline["all_primary_pairs_matched"] and
      all(c["conditional_wall_ratio"] == (2.0 if c["primary"] else 3.0) for c in baseline["comparisons"]))
for label, mutate in (
    ("missing_cost", lambda r: r.pop("costs")),
    ("nonfinite_cost", lambda r: r["costs"]["conditional_solve"].update(wall_seconds=float("nan"))),
    ("omitted_preconditioner_cost", lambda r: r["costs"]["target_SVD_used_by_optimizer"].update(wall_seconds=1.0)),
    ("false_quality", lambda r: r["quality"]["criteria"].update(original_protection_pass=False)),
    ("truncated_identity", lambda r: r["cache_sha256"].pop("B")),
):
    changed = copy.deepcopy(receipts)
    mutate(changed[0]["worker_result"]["result"])
    answer = study.summarize(changed)
    check("summary_refuses_" + label, not answer["all_primary_pairs_matched"] and
          answer["comparisons"][0]["conditional_wall_ratio"] is None and
          len(answer["rejected_successful_worker_records"]) == 1)
duplicate = study.summarize(receipts + [copy.deepcopy(receipts[0])])
check("duplicate_worker_cannot_be_silently_chosen", not duplicate["all_primary_pairs_matched"] and
      duplicate["comparisons"][0]["conditional_wall_ratio"] is None)


def fake_study(directory, fault):
    output = directory / ("study_" + fault)
    registration = {"source_commit": SOURCE_COMMIT, "freeze_sha256": FREEZE_SHA, "protocol": PROTOCOL}
    calls = {"source": 0, "children": 0}

    def source_check(*args):
        calls["source"] += 1
        if fault == "source_change" and calls["source"] >= 2:
            raise ValueError("injected_source_change")
        return registration

    def fake_child(command, **kwargs):
        calls["children"] += 1
        values = {command[i]: command[i + 1] for i in range(2, len(command), 2)}
        case, arm, rep = values["--case"], values["--arm"], int(values["--repetition"])
        target = Path(values["--output"])
        target.mkdir()
        payload = {"schema": "pft.matched-readout-worker.v1", "source_commit": SOURCE_COMMIT,
                   "source_freeze_sha256": FREEZE_SHA, "input_manifest_sha256": MANIFEST_SHA,
                   "case_id": case, "arm": arm, "repetition": rep,
                   "complete": True, "scientific_success": True, "failure": None, "integrity_errors": [],
                   "result": arm_result(case, arm)}
        if calls["children"] == 1:
            if fault == "missing_cost":
                payload["result"].pop("costs")
            elif fault == "nonfinite_json":
                payload["untrusted_extra"] = float("nan")
        (target / "RESULTS.json").write_text(json.dumps(payload))
        return SimpleNamespace(returncode=0)

    args = ["study", "--source-commit", SOURCE_COMMIT, "--input-manifest", str(directory / "metadata_only.json"),
            "--input-manifest-sha256", MANIFEST_SHA, "--output", str(output)]
    error = None
    with ExitStack() as stack:
        stack.enter_context(patch.object(sys, "argv", args))
        stack.enter_context(patch.object(study, "validate_source", side_effect=source_check))
        stack.enter_context(patch.object(study, "validate_manifest", return_value={}))
        stack.enter_context(patch.object(study.subprocess, "run", side_effect=fake_child))
        if fault == "summary_failure":
            stack.enter_context(patch.object(study, "summarize", side_effect=RuntimeError("injected_summary_failure")))
        try:
            study.main()
        except BaseException as exc:
            error = f"{type(exc).__name__}: {exc}"
    result = json.loads((output / "STUDY_RESULTS.json").read_text())
    return result, error, calls


with tempfile.TemporaryDirectory(prefix="matched_independent_") as temporary:
    temp = Path(temporary)
    good, error, calls = fake_study(temp, "valid")
    check("study_complete_27_mocked_children", error is None and good["complete"] and
          good["summary"]["all_primary_pairs_matched"] and calls["children"] == 27)
    for fault in ("missing_cost", "nonfinite_json"):
        result, error, calls = fake_study(temp, fault)
        check("study_preserves_failure_and_withholds_" + fault,
              error == "SystemExit: 2" and not result["complete"] and calls["children"] == 27 and
              len(result["records"]) == 27 and result["records"][0].get("worker_result_sha256") and
              "unusable_worker_result" in result["records"][0]["failure"] and
              all(c["conditional_wall_ratio"] is None and c["conditional_cpu_ratio"] is None
                  for c in result["summary"]["comparisons"]))
    for fault in ("source_change", "summary_failure"):
        result, error, calls = fake_study(temp, fault)
        check("study_terminal_record_survives_" + fault,
              error is not None and "injected_" in error and not result["complete"] and
              calls["children"] == 1 and len(result["unrun_plan_entries"]) == 26 and
              result["integrity_errors"] and not result["summary"]["all_primary_pairs_matched"], error=error)

    # Isolated local Git fixture of actual source bytes; no actual case archive exists.
    source = temp / "isolated_source"
    source.mkdir()
    required = ("matched_readout.py", "run_registered_arrays.py", "run_registered_study.py", "PROTOCOL.json",
                "THEORY_ZH.md", "README_ZH.md", "check_synthetic.py")
    for name in required:
        shutil.copyfile(HERE / name, source / name)
    freeze = {"files": {name: worker.sha256_file(source / name) for name in required}}
    (source / "SOURCE_FREEZE.json").write_text(json.dumps(freeze))
    for command in (("git", "init", "-q", str(source)),
                    ("git", "-C", str(source), "add", "."),
                    ("git", "-C", str(source), "-c", "user.name=synthetic-review",
                     "-c", "user.email=synthetic-review@invalid.local", "commit", "-qm", "isolated fixture")):
        subprocess.run(command, check=True, capture_output=True)
    commit = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"], check=True,
                            capture_output=True, text=True).stdout.strip()
    with patch.object(np, "load", side_effect=AssertionError("source validation must not read arrays")):
        registration = worker.validate_source(source, commit)
    check("source_preflight_exact_committed_bytes_without_array_or_torch_import",
          registration["source_commit"] == commit and "torch" not in sys.modules)
    body = (source / "matched_readout.py").read_bytes()
    (source / "matched_readout.py").write_bytes(body + b"\n# synthetic changed source\n")
    error = rejected(lambda: worker.validate_source(source, commit))
    check("changed_committed_source_refused", "frozen source hash mismatch" in error, error=error)
    (source / "matched_readout.py").write_bytes(body)
    with patch.object(worker.importlib.metadata, "version", return_value="wrong"):
        error = rejected(lambda: worker.validate_source(source, commit))
    check("wrong_torch_distribution_refused_before_import", "Torch package version" in error)

    digest = "4" * 64
    manifest = {"schema": "pft.matched-readout-inputs.v1", "registration_commit": commit,
                "source_freeze_sha256": registration["freeze_sha256"], "rho": .95,
                "probability_boundary_module_sha256": worker.NUMERICAL_MODULE_SHA,
                "parent_state_digest": digest, "upstream_probability_input_sha256": digest,
                "cases": {case: {"target_count_including_eos": count, "archive": "nonexistent.npz",
                                 "archive_sha256": digest, "arrays_sha256": {key: digest
                                  for key in ("H", "P", "R", "targets", "writable")}}
                          for case, count in worker.CASE_LENGTHS.items()}}
    manifest_path = temp / "synthetic_metadata_only.json"
    for label, change in (
        ("valid", lambda value: None),
        ("different_parent_P", lambda value: value["cases"]["case_03"]["arrays_sha256"].update(P="5" * 64)),
        ("different_probability", lambda value: value.update(rho=.9)),
        ("different_registration", lambda value: value.update(registration_commit="0" * 40)),
    ):
        changed = copy.deepcopy(manifest)
        change(changed)
        manifest_path.write_text(json.dumps(changed))
        with patch.object(np, "load", side_effect=AssertionError("manifest must not read arrays")):
            if label == "valid":
                validated = worker.validate_manifest(manifest_path, worker.sha256_file(manifest_path), registration)
                check("metadata_only_manifest_valid_control", validated == changed)
            else:
                error = rejected(lambda: worker.validate_manifest(manifest_path, worker.sha256_file(manifest_path), registration))
                check("metadata_only_manifest_refuses_" + label, bool(error), error=error)

    # Run the actual worker lifecycle with a synthetic numerical failure; no case reader is used.
    worker_output = temp / "worker_failure"
    source_calls = [0]
    def checked_source(*args):
        source_calls[0] += 1
        if source_calls[0] > 1:
            raise ValueError("injected_final_source_failure")
        return {"source_commit": SOURCE_COMMIT, "freeze_sha256": FREEZE_SHA, "protocol": PROTOCOL}
    argv = ["worker", "--source-commit", SOURCE_COMMIT, "--input-manifest", str(manifest_path),
            "--input-manifest-sha256", MANIFEST_SHA, "--case", "case_01", "--arm", "svd",
            "--repetition", "0", "--output", str(worker_output)]
    with patch.object(sys, "argv", argv), patch.object(worker, "validate_source", side_effect=checked_source), \
         patch.object(worker, "validate_manifest", return_value={}), \
         patch.object(worker, "read_case", side_effect=ValueError("injected_synthetic_input_failure")):
        error = rejected(worker.main)
    failed = json.loads((worker_output / "RESULTS.json").read_text())
    check("worker_preserves_original_failure_and_final_source_failure", error == "ValueError: injected_synthetic_input_failure"
          and not failed["complete"] and not failed["scientific_success"] and failed["input_arrays_read"] == 0
          and "injected_final_source_failure" in failed["integrity_errors"][0])

# Only these small newly defined arrays enter a real numerical backend.
H = np.array([[1., 0., 2., 0., 0.], [0., 1., 0., 3., 0.]])
P = np.array([[0., 0., 0., 0., 1.]])
R = np.array([[.5], [-1.]])
import torch

observed = {"backward": 0, "closure_invocations": 0, "metrics": 0, "optimizers": []}
original_backward, original_init = torch.Tensor.backward, torch.optim.LBFGS.__init__
original_step, original_metrics = torch.optim.LBFGS.step, core.candidate_metrics


def counted_backward(self, *args, **kwargs):
    observed["backward"] += 1
    return original_backward(self, *args, **kwargs)


def counted_init(self, params, *args, **kwargs):
    observed["optimizers"].append((self, [p.detach().clone() for p in params], list(params)))
    return original_init(self, params, *args, **kwargs)


def counted_step(self, closure):
    def entered():
        observed["closure_invocations"] += 1
        return closure()
    return original_step(self, entered)


def counted_metrics(*args, **kwargs):
    observed["metrics"] += 1
    return original_metrics(*args, **kwargs)


with patch.object(torch.Tensor, "backward", counted_backward), patch.object(torch.optim.LBFGS, "__init__", counted_init), \
     patch.object(torch.optim.LBFGS, "step", counted_step), patch.object(core, "candidate_metrics", counted_metrics):
    update, report = core.solve_arm(H, P, R, "lbfgs_shared_svd")
check("fixed_warmup_and_actual_optimizer_are_distinct_zero_initialized_instances",
      len(observed["optimizers"]) == 2 and observed["optimizers"][0][0] is not observed["optimizers"][1][0]
      and all(torch.count_nonzero(p) == 0 for _, parameters, _ in observed["optimizers"] for p in parameters)
      and [list(entry[1][0].shape) for entry in observed["optimizers"]] == [[1], [2, 1]])
check("actual_backward_and_callback_entries_match_including_warmup",
      observed["backward"] == report["all_backward_calls_including_backend_warmup"] and
      observed["closure_invocations"] == report["all_closure_invocations_including_backend_warmup"] and
      report["backend"]["backend_warmup_backward_calls"] == 2 and
      report["backend"]["backend_warmup_closure_calls"] == 2,
      observed_backward=observed["backward"], observed_callback_entries=observed["closure_invocations"])
check("all_common_and_optimizer_diagnostic_gradients_counted", observed["metrics"] == 2 ==
      report["common_validation_numpy_gradient_diagnostics"] and
      report["algorithm"]["numpy_parameter_gradient_diagnostics"] == 1)
study.validate_successful_result(report, "lbfgs_shared_svd")
check("real_synthetic_arm_costs_and_quality_accepted_by_consumer", update is not None and
      report["quality"]["same_boundary_and_minimum_norm_quality"])

problem = core.prepare_problem(H, P, R)
cache = core.target_cache(problem)
before_invocations, before_backward = observed["closure_invocations"], observed["backward"]
with patch.object(torch.Tensor, "backward", counted_backward), patch.object(torch.optim.LBFGS, "__init__", counted_init), \
     patch.object(torch.optim.LBFGS, "step", counted_step):
    update, budget = core.solve_lbfgs(problem, cache, arm="lbfgs_shared_svd", torch=torch,
                                    settings=replace(core.REGISTERED_SETTINGS, lbfgs_max_eval=1, lbfgs_max_iter=5))
check("hard_budget_counts_refused_callback_without_objective_or_backward",
      observed["closure_invocations"] - before_invocations == budget["closure_invocations"] == 2 and
      budget["closure_calls"] == 1 and budget["closure_budget_refusals"] == 1 and
      observed["backward"] - before_backward == budget["backward_calls"] == budget["backward_calls_completed"] == 1,
      callback_entries=budget["closure_invocations"], objective_evaluations=budget["closure_calls"],
      refused_callbacks=budget["closure_budget_refusals"], backward_calls=budget["backward_calls"])
check("budget_failure_discards_trial_and_actually_resets_parameter", update is None and
      budget["candidate_discarded_and_parameter_reset_to_zero"] and
      all(torch.count_nonzero(p) == 0 for p in observed["optimizers"][-1][2]) and
      budget["numpy_parameter_gradient_diagnostics"] == 0)

result = {"schema": "pft.matched-readout-independent-checks.v1", "all_passed": all(r["passed"] for r in RECORDS),
          "count": len(RECORDS), "records": RECORDS, "actual_saved_case_arrays_read": 0,
          "checkpoint_reads": 0, "actual_model_calls": 0, "actual_registered_workers_launched": 0,
          "mocked_study_child_dispatches": 83,
          "scope": "Pure receipts and mocked lifecycle failures; isolated local source Git fixture; one tiny synthetic shared-SVD solve and one forced-budget solve. No real case arrays.",
          "source_sha256": {name: worker.sha256_file(HERE / name) for name in
                            ("matched_readout.py", "run_registered_arrays.py", "run_registered_study.py",
                             "PROTOCOL.json", "check_synthetic.py", "check_independent_review.py")}}
worker.durable_json(HERE / "INDEPENDENT_CHECK_RESULTS.json", result)
print(json.dumps({"all_passed": result["all_passed"], "count": result["count"],
                  "actual_saved_case_arrays_read": 0, "checkpoint_reads": 0, "actual_model_calls": 0}))
