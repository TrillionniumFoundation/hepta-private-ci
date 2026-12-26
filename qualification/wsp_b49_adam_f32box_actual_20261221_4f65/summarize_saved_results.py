"""Describe already saved outcomes; no model, loss, sigmoid, gradient or candidate calls."""
import collections
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads((ROOT / path).read_text())


def pin(path):
    raw = (ROOT / path).read_bytes()
    return {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with (ROOT / path).open("x") as f:
        json.dump(value, f, indent=2, ensure_ascii=False, sort_keys=True); f.write("\n")


a = load("execution_local/scientific/RESULT.json")
b = load("storage_repair_v1/execution/scientific/RESULT.json")
ar, br = load("LOCAL_RUN_RECEIPT.json"), load("storage_repair_v1/LOCAL_RUN_RECEIPT.json")
quality = b["paired_actual_quality"]
rows = [json.loads(x) for x in (ROOT / "storage_repair_v1/execution/scientific/PAIRED_HEAD_ROWS.jsonl").read_text().splitlines()]
regressions = [x for x in rows if x["baseline_match"] and not x["candidate_match"]]
repairs = [x for x in rows if not x["baseline_match"] and x["candidate_match"]]
assert len(rows) == 2288 and len(regressions) == len(quality["regressions_relative_to_current_platform_baseline"])
transition = lambda items: {f"{a}->{b}": count for (a,b),count in sorted(collections.Counter((x["baseline_action"],x["candidate_action"]) for x in items).items())}
failure_count = len(quality["same2271_protection_failures"])
aggregate = {"baseline_correct": quality["baseline_correct"], "candidate_correct": quality["candidate_correct"],
             "rows": 2288, "repairs": len(repairs), "regressions": len(regressions),
             "protected_2271_failures": failure_count, "protected_2271_correct": 2271-failure_count,
             "same50_correct": quality["same50_pass_count"], "remaining_exposed17_correct": quality["unconstrained17_pass_count"],
             "regression_transitions": transition(regressions), "repair_transitions": transition(repairs),
             "continuation_to_terminal_regressions": sum(x["baseline_action"] < 4 <= x["candidate_action"] for x in regressions),
             "terminal_to_terminal_regressions": sum(x["baseline_action"] >= 4 and x["candidate_action"] >= 4 for x in regressions),
             "baseline_Q03_and_candidate_Q03_byte_identity": quality["new_platform_fixed_Q03_byte_identity_pass"],
             "baseline_Q_bytes_equal_historical": not quality["baseline_vs_old_Q_byte_difference_positions"],
             "baseline_actions_equal_historical": not quality["baseline_vs_old_action_difference_positions"],
             "protected_label_counts": dict(sorted(collections.Counter(x["target"] for x in rows if x["protected"]).items())),
             "baseline_action_counts": dict(sorted(collections.Counter(x["baseline_action"] for x in rows).items())),
             "candidate_action_counts": dict(sorted(collections.Counter(x["candidate_action"] for x in rows).items())),
             "both_terminal_actions_legal_count": sum(4 in x["legal"] and 5 in x["legal"] for x in rows)}
save("STORAGE_REPAIR_PUBLIC_SUMMARY.json", {"schema": "hepta.b49-storage-repair-public-summary.v1",
     "scientific_key": b["scientific_key"], "status": b["status"], "scientific_completed": b["scientific_completed"],
     "geometry": b["geometry"], "quality": aggregate, "counts": b["counts"], "storage_counts": b["storage_counts"],
     "cost_by_stage": b["cost_by_stage"], "worker_CPU_seconds": b["CPU_seconds"], "worker_wall_seconds": b["wall_seconds"],
     "all_states_historically_exposed": True, "new_training_updates": 0, "cumulative_candidates": 2,
     "candidate_accepted": False, "production_checkpoint_modified": False, "NDU_or_OOS_qualified": False,
     "source_result": pin("storage_repair_v1/execution/scientific/RESULT.json")})

components = []
for label, result, receipt in (("original_1000_step_adam",a,ar),("deterministic_storage_repair_and_pair",b,br)):
    components.append({"phase": label, "scientific_key": result["scientific_key"],
                       "worker_CPU_seconds": result["CPU_seconds"], "worker_wall_seconds": result["wall_seconds"],
                       "child_user_CPU_seconds": receipt["scientific_child_user_CPU_seconds"],
                       "child_system_CPU_seconds": receipt["scientific_child_system_CPU_seconds"],
                       "child_wall_seconds": receipt["scientific_child_wall_seconds"],
                       "wrapper_CPU_seconds": receipt["wrapper_CPU_seconds"],
                       "wrapper_inclusive_wall_seconds": receipt["wrapper_inclusive_wall_seconds"],
                       "candidates": result["counts"]["candidate_checkpoints_created"],
                       "training_updates": result["counts"]["adam_updates_completed"],
                       "actual_heads": result["counts"]["baseline_actual_heads_completed"]+result["counts"]["candidate_actual_heads_completed"]})
sums = {k: sum(x[k] for x in components) for k in components[0] if k not in ("phase","scientific_key")}
save("COST_LEDGER.json", {"schema": "hepta.b49-two-key-cost-ledger.v1", "scientific_components": components,
     "scientific_totals": sums, "synthetic_gradient_review": load("INDEPENDENT_NUMERIC_REVIEW.json"),
     "environment_preflight_CPU_seconds": load("LOCAL_ENVIRONMENT_PREFLIGHT.json")["cpu_seconds"],
     "own_synthetic_storage_review": load("storage_repair_v1/SYNTHETIC_REVIEW.json"),
     "independent_synthetic_storage_review": load("storage_repair_v1/INDEPENDENT_REVIEW.json")["independent_synthetic_checks"],
     "historical_selected_direct_components": load("HISTORICAL_COST_SELECTED_COMPONENTS.json"),
     "cost_interpretation": "Worker CPU is nested in child CPU; do not add both. Wrapper CPU excludes child CPU. Wall sums are component elapsed times, not full conversational research duration. Cloud routing, retrieval, reasoning and archival overhead remain separately recorded or unmeasured; historical costs are partial, across platforms and different target counts."})
historical = load("historical_sources/DIRECT_PAIRED2288_RESULT.json")
comparison = {"schema": "hepta.b49-historical-and-new-comparison.v1", "baseline": {"correct": 2267,"total": 2288,"same50_correct":46},
              "historical_direct_edit": {"target_states":50,"new_execution_this_turn":False,"correct":2186,"total":2288,"same50_correct":50,"repairs":5,"regressions":86,"accepted":False,"source":pin("historical_sources/DIRECT_PAIRED2288_RESULT.json")},
              "original_fixed_1000_step_adam": {"training_states":2271,"training_updates":1000,"candidate_number":1,"actual_heads":0,"accepted":False,"reason":"RN32 stored eta violation","training_CE_initial":a["training"]["initial_loss_at_original_BP4_saved_Q_surrogate"],"training_CE_final_unrounded":a["training"]["final_unrounded_training_loss"]},
              "new_storage_repaired_adam":dict(aggregate,candidate_number=2,new_training_updates=0,accepted=False),
              "scientific_totals":sums,"comparability_limits":["Historical direct edit targeted50; Adam CE trained2271. This is not an equal-objective or equal-data ablation.","All2288 rows exposed. No fresh OOS, NDU or deployment result.","Fixed1000 updates does not prove convergence or represent every possible training method.","Storage repair is a new method and second candidate; original single-candidate failure remains.","Same new platform baseline/candidate is paired; historical direct candidate was not rerun in this new experiment."],
              "new_saved_output_aggregation_only":True,"new_model_or_loss_calls":0}
save("COMPARISON_SUMMARY.json",comparison)
print(json.dumps({"summary_written":True,"quality":aggregate,"scientific_totals":sums},sort_keys=True))
