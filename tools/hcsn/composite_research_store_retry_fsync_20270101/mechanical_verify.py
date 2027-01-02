"""Frozen mechanical cases. Three cold processes replay only the old 12 rows."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from bundle_io import (ROOT, FROZEN, canonical, digest, document, load_protocol,
                       regular_bytes, require_sources, write_new)
from research_store import ResearchStore


def main():
    protocol, protocol_sha = load_protocol()
    output = ROOT / "mechanical_results_v1"
    output.mkdir(exist_ok=False)
    logs = output / "processes"
    logs.mkdir()
    checks, processes, replays = [], [], []
    started = time.perf_counter()

    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))
        if not passed:
            raise AssertionError(name)

    def prepare(command, path, label, *extra):
        receipt = logs / (label + ".json")
        cmd = [sys.executable, str(ROOT / "store_cli.py"), command, "--store", str(path),
               "--output", str(receipt), *map(str, extra)]
        return cmd, receipt

    def capture(command, receipt, label):
        result = subprocess.run(command, capture_output=True, timeout=40, cwd=ROOT)
        (logs / (label + ".stdout")).write_bytes(result.stdout)
        (logs / (label + ".stderr")).write_bytes(result.stderr)
        processes.append(dict(label=label, command=command, returncode=result.returncode))
        value = document(regular_bytes(receipt))
        if value.get("ok") and value["result"].get("schema") == "hepta.composite-store.cold-replay.v1":
            replays.append(value["result"])
        return result.returncode, value

    def call(command, path, label, *extra):
        return capture(*prepare(command, path, label, *extra), label)

    def create(path, name, mode="test_only"):
        rc, value = call("create", path, name, "--mode", mode, "--store-id", name)
        check(name + "/created", rc == 0 and value["ok"])
        return ResearchStore(path)

    def save_request(label, request):
        path = output / (label + ".request.json")
        write_new(path, request)
        return path

    def apply(store, label, request, evidence=None):
        args = ["--request", save_request(label, request)]
        if evidence is not None:
            args += ["--evidence", evidence]
        return call("apply", store.path, label, *args)

    def reject_unchanged(store, label, request, evidence=None):
        before = regular_bytes(store.path / "state.json")
        rc, value = apply(store, label, request, evidence)
        check(label + "/rejected", rc == 2 and value["ok"] is False)
        check(label + "/no_mutation", regular_bytes(store.path / "state.json") == before)

    try:
        accepted = FROZEN / "TEST_ONLY_ELIGIBLE.json"
        accepted_sha = digest(regular_bytes(accepted))
        store = create(output / "test_store", "test-lifecycle")
        initial = store.snapshot()
        check("initial_parent_revision_zero", initial["revision"] == 0 and initial["active_bundle_id"] == protocol["bundles"]["parent_only"])
        rc, parent_cold = call("replay", store.path, "cold_parent_before")
        check("parent_actual_cold_success", rc == 0 and parent_cold["ok"])
        missing = store.request("adopt", "missing-final", initial, evidence_sha256="0" * 64)
        reject_unchanged(store, "missing_final", missing)
        failed = FROZEN / "TEST_ONLY_REJECTED.json"
        request = store.request("adopt", "failed-evaluation", initial, evidence_sha256=digest(regular_bytes(failed)))
        reject_unchanged(store, "failed_evaluation", request, failed)
        request = store.request("adopt", "adopt-one", initial, evidence_sha256=accepted_sha)
        path = save_request("fault_before_replace", request)
        fault_path = logs / "fault_before_replace.json"
        command = [sys.executable, str(ROOT / "fault_control.py"), "--store", str(store.path),
                   "--request", str(path), "--evidence", str(accepted), "--output", str(fault_path)]
        fault = subprocess.run(command, capture_output=True, timeout=40, cwd=ROOT)
        (logs / "fault_before_replace.stdout").write_bytes(fault.stdout)
        (logs / "fault_before_replace.stderr").write_bytes(fault.stderr)
        processes.append(dict(label="fault_before_replace", command=command, returncode=fault.returncode))
        fault_value = document(regular_bytes(fault_path))
        check("failed_replace_keeps_state_and_pending_evidence", fault.returncode == 0 and fault_value["state_unchanged"] and bool(fault_value["pending_files_retained"]))
        rc, adopted = apply(store, "adopt_one", request, accepted)
        check("test_only_adoption_committed", rc == 0 and adopted["ok"] and adopted["result"]["record"]["receipt"]["qualification"]["scientific_adoption"] is False)
        after_adopt = store.snapshot()
        check("receipt_and_pointer_one_revision", after_adopt["revision"] == 1 and after_adopt["active_bundle_id"] == protocol["bundles"]["safe_composite"])
        rc, safe_cold = call("replay", store.path, "cold_safe_after")
        check("safe_actual_cold_success", rc == 0 and safe_cold["ok"])
        before = regular_bytes(store.path / "state.json")
        rc, retry = apply(store, "exact_adopt_retry", request)
        check("exact_retry_uses_durable_receipt_without_evidence_reread", rc == 0 and retry["result"]["idempotent_retry"] and retry["result"]["record"] == adopted["result"]["record"])
        check("exact_retry_no_mutation", regular_bytes(store.path / "state.json") == before)
        conflicting = dict(request, reason="changed-semantics")
        reject_unchanged(store, "conflicting_operation", conflicting, accepted)
        stale = dict(request, operation_id="new-stale-operation")
        reject_unchanged(store, "stale_parent_revision", stale, accepted)
        wrong_store = dict(request, operation_id="wrong-store", store_id="another-store", expected_revision=1,
                           expected_active_bundle_id=after_adopt["active_bundle_id"])
        reject_unchanged(store, "wrong_store_identity", wrong_store, accepted)
        stale_caught = False
        try:
            store.assert_current(initial)
        except ValueError:
            stale_caught = True
        check("stale_consumer_snapshot_rejected", stale_caught)
        rollback = store.request("rollback", "rollback-one", after_adopt, reason="explicit-research-rollback")
        rc, rolled = apply(store, "rollback_one", rollback)
        check("rollback_committed", rc == 0 and rolled["ok"])
        after_rollback = store.snapshot()
        check("rollback_parent_new_revision", after_rollback["revision"] == 2 and after_rollback["active_bundle_id"] == initial["active_bundle_id"])
        rc, parent_again = call("replay", store.path, "cold_parent_rollback")
        check("rollback_actual_cold_success", rc == 0 and parent_again["ok"])
        check("parent_cold_predictions_exactly_restored", parent_again["result"]["outputs"] == parent_cold["result"]["outputs"])
        check("rollback_invalidates_old_epoch", parent_again["result"]["last_token"]["epoch"] == 3 and parent_cold["result"]["last_token"]["epoch"] == 1)
        before = regular_bytes(store.path / "state.json")
        rc, late = apply(store, "late_adopt_retry_after_rollback", request)
        check("late_retry_cannot_reactivate_old_adoption", rc == 0 and late["result"]["record"] == adopted["result"]["record"] and regular_bytes(store.path / "state.json") == before)
        rc, late_rollback = apply(store, "exact_rollback_retry", rollback)
        check("rollback_retry_does_not_increment_revision", rc == 0 and late_rollback["result"]["record"] == rolled["result"]["record"] and regular_bytes(store.path / "state.json") == before)
        previous = json.loads(regular_bytes(FROZEN / "PREVIOUS_PREDICTIONS.json"))["outputs"]
        expected = {row["episode_id"]: row["probabilities"] for row in previous}
        check("safe_cold_matches_existing_frozen_predictor", all(row["probability_plus"] == expected[row["replay_id"]]["safe_gate"] for row in safe_cold["result"]["outputs"]))
        check("parent_cold_matches_existing_frozen_predictor", all(row["probability_plus"] == expected[row["replay_id"]]["parent"] for row in parent_cold["result"]["outputs"]))
        qualified = create(output / "qualified_negative_store", "qualified-negative", "qualified_research")
        for name, folder in (("fixture_cannot_qualify_science", "FAKE_FINAL"), ("failed_science_rejected", "FAILED_FINAL")):
            evidence = FROZEN / folder
            sha = digest(regular_bytes(evidence / "FINAL_EXECUTION_DECISION.json"))
            req = qualified.request("adopt", name, qualified.snapshot(), evidence_sha256=sha)
            reject_unchanged(qualified, name, req, evidence)
        req = qualified.request("adopt", "raw-score-only", qualified.snapshot(), evidence_sha256="0" * 64)
        reject_unchanged(qualified, "raw_score_without_final_rejected", req, FROZEN / "RAW_SCORE_ONLY")
        competing = create(output / "competing_store", "competing-writers")
        expected_start = competing.snapshot()
        jobs = []
        for label in ("competing_a", "competing_b"):
            req = competing.request("adopt", label, expected_start, evidence_sha256=accepted_sha)
            req_path = save_request(label, req)
            command, receipt = prepare("apply", competing.path, label, "--request", req_path, "--evidence", accepted)
            jobs.append((label, command, receipt, subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)))
        outcomes = []
        for label, command, receipt, process in jobs:
            stdout, stderr = process.communicate(timeout=40)
            (logs / (label + ".stdout")).write_bytes(stdout)
            (logs / (label + ".stderr")).write_bytes(stderr)
            processes.append(dict(label=label, command=command, returncode=process.returncode))
            outcomes.append(document(regular_bytes(receipt))["ok"])
        check("flock_competing_processes_exactly_one_commit", sorted(outcomes) == [False, True] and competing.snapshot()["revision"] == 1)
        bounded = create(output / "bounded_store", "bounded-history")
        first_request, first_record = None, None
        for index in range(protocol["max_history"]):
            action = "adopt" if index % 2 == 0 else "rollback"
            req = bounded.request(action, "bounded-" + str(index), bounded.snapshot(),
                                  evidence_sha256=accepted_sha if action == "adopt" else None)
            rc, value = apply(bounded, "bounded_" + str(index), req, accepted if action == "adopt" else None)
            check("bounded_commit_" + str(index), rc == 0 and value["ok"])
            if index == 0:
                first_request, first_record = req, value["result"]["record"]
        req = bounded.request("adopt", "capacity-overflow", bounded.snapshot(), evidence_sha256=accepted_sha)
        reject_unchanged(bounded, "bounded_history_refuses_eviction", req, accepted)
        before = regular_bytes(bounded.path / "state.json")
        rc, value = apply(bounded, "bounded_late_exact_retry", first_request)
        check("exact_retry_survives_full_ledger", rc == 0 and value["result"]["record"] == first_record and regular_bytes(bounded.path / "state.json") == before)
        corrupted = create(output / "corrupted_fixture_store", "corrupted-fixture")
        original_raw = regular_bytes(corrupted.path / "state.json")
        write_new(output / "CORRUPTION_ORIGINAL_STATE.json", document(original_raw))
        damaged = document(original_raw)
        damaged["bundles"][damaged["active_bundle_id"]]["ordered_cells"][0]["artifact_base64"] = "AA=="
        (corrupted.path / "state.json").write_bytes(canonical(damaged))
        damaged_raw = regular_bytes(corrupted.path / "state.json")
        rc, value = call("snapshot", corrupted.path, "corrupt_bundle_rejected")
        check("modified_bundle_rejected_without_repair", rc == 2 and value["ok"] is False and regular_bytes(corrupted.path / "state.json") == damaged_raw)
        require_sources(protocol)
        total = {key: sum(row["counts"][key] for row in replays)
                 for key in ("episodes", "actual_model_initial", "actual_model_observe", "actual_model_forecast", "safety_calls")}
        check("three_distinct_cold_processes", len(replays) == 3 and len({row["pid"] for row in replays}) == 3 and all(row["pid"] != os.getpid() for row in replays))
        check("all_actual_forwards_accounted", total == protocol["expected_cold_counts"])
        check("all_histories_label_free_and_reused", all(row["new_independent_samples"] == 0 and row["labels_read"] is False and row["checkpoint_imported"] is False for row in replays))
        check("original_NoUpdate_preserved", digest(regular_bytes(FROZEN / "BASELINE_NOUPDATE.json")) == protocol["frozen_inputs"]["frozen_v1/BASELINE_NOUPDATE.json"])
        result = dict(schema="hepta.composite-store.mechanical-verification.v1", protocol_sha256=protocol_sha,
                      all_passed=all(row["passed"] for row in checks), checks=checks,
                      checks_passed=sum(row["passed"] for row in checks), process_count=len(processes),
                      processes=processes, actual_counts=total, new_independent_samples=0,
                      actual_scientific_adoptions=0, test_only_fixture_adoptions=True,
                      independent_histories_reused=12, task_labels_read=False,
                      production_model_modified=False, external_checkpoint_imported=False,
                      elapsed_seconds=time.perf_counter() - started,
                      native_HeptaCell_or_NDU_ABI_integration=False,
                      source_sha256=protocol["sources"])
        write_new(output / "MECHANICAL_RESULTS.json", result)
        print(canonical({key: result[key] for key in ("all_passed", "checks_passed", "actual_counts", "process_count")}).decode())
    except BaseException as exc:
        failed_counts = {key: sum(row["counts"][key] for row in replays)
                         for key in ("episodes", "actual_model_initial", "actual_model_observe", "actual_model_forecast", "safety_calls")}
        write_new(output / "FAILED_VERIFICATION.json", dict(error_type=type(exc).__name__, message=str(exc),
                  completed_checks=checks, processes=processes, completed_cold_counts=failed_counts,
                  protocol_sha256=protocol_sha, new_independent_samples=0,
                  elapsed_seconds=time.perf_counter() - started))
        raise


if __name__ == "__main__":
    main()
