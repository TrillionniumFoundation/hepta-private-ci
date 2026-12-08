"""Independent small-original cross-binding and descriptive coverage review."""

from pathlib import Path
from collections import Counter
import hashlib
import json


ROOT = Path(__file__).resolve().parent / "dynamic_actor_operations_v1"


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


gate_root = ROOT / "full_original_collection"
gate = read(gate_root / "QUALIFIED.json")
ledger = read(gate_root / "OFFICIAL_ATTEMPTED_LEDGER.json")
science = read(gate_root / "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json")
assert gate["overall_execution_qualification"] is True
assert gate["official_attempted_ledger_sha256"] == sha(gate_root / "OFFICIAL_ATTEMPTED_LEDGER.json")
assert gate["scientific_files_sha256"] == sha(gate_root / "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json")
assert ledger["substituted_or_retried_scientific_tasks"] == []
assert ledger["unresolved_or_failed_scientific_tasks"] == []
assert len(ledger["records"]) == len(science["tasks"]) == gate["original_scientific_attempts"] == 4
counts, actions, cost = Counter(), Counter(), Counter()
rows, estimates, roots = [], [], []
for i, record in enumerate(ledger["records"]):
    directory = ROOT / f"task-{i:02d}" / "retained_original_small"
    task_path = directory / "raw/scientific_result/TASK.json"
    qual_path = directory / "raw/scientific_result/QUALIFICATION.json"
    verify_path = directory / "VERIFIED.json"
    task, qualification, verified = read(task_path), read(qual_path), read(verify_path)
    assert sha(task_path) == record["task_sha256"] == science["tasks"][i]["task_sha256"] == verified["task_sha256"]
    assert sha(verify_path) == record["verified_sha256"]
    assert sha(qual_path) == task["qualification_sha256"]
    assert task["counts"] == qualification["counts"] == verified["counts"] == record["counts"]
    assert task["status"] == "complete" and verified["status"] == "original_complete_retained"
    assert verified["scientific_files_qualified"] and verified["all_raw_bytes_and_exact_set_verified"]
    assert task["model_unchanged"] and qualification["model_before"] == qualification["model_after"]
    assert task["global_torch_rng_before_sha256"] == task["global_torch_rng_after_sha256"]
    assert task["environment_sha256"] == gate["environment_sha256"]
    assert task["protocol_sha256"] == gate["protocol_sha256"]
    assert not task["TRAIN_DEV_TEST_opened"] and task["optimizer_updates"] == 0
    counts.update(task["counts"])
    for name in ["raw_regular_files", "raw_bytes_including_index", "archive_bytes",
                 "actual_provider_export_bytes", "actual_provider_export_files",
                 "actual_controller_metadata_bytes", "actual_controller_metadata_files"]:
        cost[name] += verified[name]
    for estimate in qualification["estimates"]:
        assert estimate["recorded_analytic_score_passed"] and estimate["recorded_gradient_matches_return"]
        assert estimate["postprocess"]["three_same_root_gradients_correlated"]
        estimates.append({"ancestor": task["ancestor"], **estimate})
        roots.extend(estimate["roots"])
        for root in estimate["roots"]:
            actions.update(root["action_histogram"])
    rows.append({"ancestor": task["ancestor"], "task_sha256": sha(task_path),
        "qualification_sha256": sha(qual_path), "verified_sha256": sha(verify_path),
        "roots": task["completed_root_queries"], "counts": task["counts"],
        "archive_sha256": verified["archive_sha256"], "archive_bytes": verified["archive_bytes"]})
assert dict(counts) == gate["counts"] == science["counts"]
assert len(estimates) == 8 and len(roots) == gate["completed_root_queries"] == 11
report = {"schema": "hepta.dynamic-actor.root-independent-original-review.v1", "status": "passed",
    "gate_sha256": sha(gate_root / "QUALIFIED.json"), "original_tasks": rows,
    "counts": dict(counts), "retained_cost": dict(cost), "estimates": len(estimates),
    "rejected_roots": sum(not r["accepted"] for r in roots), "action_histogram": dict(actions),
    "native_cap_outcomes_observed": sum(e["declared_cap_zero_gradient"] for e in estimates),
    "native_analytic_score_max_absolute_error": max(r["analytic_max_absolute_error"] for r in roots),
    "hit_coordinates": sum(r["hit_coordinates"] for r in roots),
    "survivor_coordinates": sum(r["survivor_coordinates"] for r in roots),
    "per_estimate_descriptive_norms": [{"ancestor": e["ancestor"], "index": e["index"],
        "success": e["gradient_L2"], "centered": e["postprocess"]["centered_cycle_L2"],
        "own_excluded": e["postprocess"]["own_excluded_cycle_L2"]} for e in estimates],
    "scope": {"root_review_read_original_small_files": True,
        "full_raw_file_verification_performed_by_pinned_remote_retainer": True,
        "root_reran_native_or_raw_tensor_reconstruction": False, "new_neural_calls": 0,
        "new_provider_calls": 0, "optimizer_updates": 0,
        "paired_gradients_are_correlated": True, "ancestors_are_not_pooled_as_one_iid_population": True,
        "variance_or_training_benefit_claimed": False}}
output = ROOT / "ROOT_INDEPENDENT_QUALIFIED_REVIEW.json"
with output.open("x") as stream:
    json.dump(report, stream, indent=2, sort_keys=True); stream.write("\n")
print(json.dumps({"review_sha256": sha(output), "counts": dict(counts), "retained_cost": dict(cost),
                  "native_cap_outcomes": report["native_cap_outcomes_observed"]}, sort_keys=True))
