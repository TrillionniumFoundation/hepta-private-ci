"""Cross-check saved research records only. No model, test, compiler or experiment runs."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
BASE = HERE / "sources" / "research"
CORE = BASE / "hepta-wsp-coretab-churn-fixture-compatible-20261221-0b80-r1"
TWIG = BASE / "wsp_twig_replication_20261221_0b80"
SCAN = BASE / "wsp_scan_backprop_comparison_20261221_a467"
INPUTS = {}
CHECKS = []


def raw(path):
    data = path.read_bytes()
    INPUTS[str(path.relative_to(HERE))] = {
        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()
    }
    return data


def read(path):
    return json.loads(raw(path))


def check(name, condition, observation):
    assert condition, name
    CHECKS.append({"name": name, "passed": True, "observation": observation})


cr = read(CORE / "replay/outputs/RESULT.json")
cb = read(CORE / "replay/outputs/BUILD_RECORDS.json")
cc = read(CORE / "replay/outputs/REFERENCE_COMPARISON.json")
cn = read(CORE / "replay/outputs/NUMERIC_PROFILE.json")
counts = cr["counts"]
check("core_saved_evaluation_returned", cr["passed"] and cr["official_evaluate_completed"],
      {"stage": cr["stage"], "evaluate_returned": counts["evaluate_returned"]})
check("core_build_rows", len(cb) == 6 and sum(x["rows"] for x in cb) == 16665
      == counts["build_rows_at_call_intent"],
      {"builds": len(cb), "rows": sum(x["rows"] for x in cb)})
check("core_call_counts", (counts["evaluate_returned"], counts["build_completed"],
      counts["forward_completed"], counts["auc_completed"]) == (1, 6, 5, 6),
      {"evaluate": 1, "build": 6, "forward": 5, "auc": 6})
check("core_compatibility_not_environment_identity",
      cc["mode_chosen_before_execution"] == cn["reference_mode"] == "OFFICIAL_COMPATIBLE",
      {"mode": cn["reference_mode"], "python": cn["python_version"],
       "numpy": cn["packages"]["numpy"]["version"]})
check("core_saved_author_oof_unavailable",
      cc["saved_author_oof_logits_available"] is False,
      {"all_author_oof_logits_equality_established": False})
check("core_result_has_no_optimizer_or_new_world",
      counts["optimizer_steps"] == counts["external_agent_calls"] ==
      counts["new_worlds"] == counts["new_test_rows"] == 0,
      {"this_checks_saved_counts_only": True})

tr = read(TWIG / "transformer/RESULT.json")
ts = read(TWIG / "transformer/ROOT_SCIENCE_STATUS.json")
tc = read(TWIG / "checks/RESULT.json")
t = tr["counts"]
check("twig_saved_durable_exit_zero", ts["state"] == "succeeded" and
      ts["exit_code"] == 0 and ts["terminal_publication_confirmed"] is True,
      {"job_id": ts["job_id"], "exit_code": ts["exit_code"]})
check("twig_edit_and_keep_identity_count", t["published_identity_checks"] ==
      t["edits"] + t["keeps"] == 51,
      {"edits": t["edits"], "keeps": t["keeps"], "identities": 51})
check("twig_actual_replanning_count", t["plan_entered"] == t["plan_returned"] ==
      t["initial_plan_returned"] + t["replay_plan_returned"] == 92,
      {"initial": 46, "apply_internal_replan": 46, "actual_total": 92})
check("twig_saved_success_is_parameter_construction",
      tr["scientific_forward_calls"] == tr["games"] == tr["gradient_steps"] ==
      tr["optimizer_steps"] == tr["author_model_calls"] == 0,
      {"parent_graph_scope": tr["parent_graph"]})
check("twig_offline_checker_scope", tc["exit_code"] == 0 and
      len(tc["checker_start_headers"]) == 9 and
      tc["new_games"] == tc["neural_forwards"] ==
      tc["new_scientific_outcomes_generated"] == 0,
      {"checker_count": 9, "interpretation": tc["interpretation"]})

sel = read(SCAN / "training_evidence/SELECTION_FROZEN.json")
final = read(SCAN / "FINAL_COMPARISON.json")
sr = read(SCAN / "same257_readout/RESULT.json")
sp = read(SCAN / "same257_readout/PROTOCOL.json")
recon = read(SCAN / "same257_readout/RECONSTRUCTION.json")
geometry = read(SCAN / "EDIT_GEOMETRY.json")
interrupted = read(SCAN / "CPU_GRID_INTERRUPTION.json")
ledger = [json.loads(x) for x in raw(SCAN / "same257_readout/FORWARD_LEDGER.jsonl").splitlines()]
check("scan_eight_completed_ten_step_candidates",
      len(sel["candidates"]) == 8 and sum(x["steps"] for x in sel["candidates"]) ==
      sel["counts"]["backward_completed"] == sel["counts"]["optimizer_steps_completed"] == 80,
      {"candidates": 8, "completed_updates": 80, "completed_backwards": 80,
       "unknown_first_attempt_excluded": True})
family_selection = {}
for name in ("seq_grad_full", "seq_grad_emb_head", "seq_grad_new_row", "same257"):
    f = read(SCAN / "training_evidence/families" / (name + ".json"))
    base = {"name": "base", "training_ce": f["base_candidate_training_ce"],
            "changed_coordinates": 0, "grid_index": -1}
    chosen = min([base, *f["candidates"]],
                 key=lambda x: (x["training_ce"], x["changed_coordinates"], x["grid_index"]))
    assert chosen["name"] == f["selected"]["name"] == sel["selected"][name]["name"]
    family_selection[name] = chosen["name"]
check("scan_frozen_training_ce_selector_recomputed_from_saved_numbers", True, family_selection)
check("scan_combined_training_readout_process_failed",
      final["training_process_receipt"]["returncode"] == 1,
      {"returncode": 1, "sent_graceful_budget_alarm":
       final["training_process_receipt"]["sent_graceful_budget_alarm"]})
check("scan_original_partial_work_remains_unknown",
      interrupted["partial_backward_calls"] is None and
      interrupted["partial_optimizer_steps"] is None and
      final["interrupted_first_attempt_extra_counts"] == "unknown",
      {"not_zero": True, "not_invented": True})
check("scan_same257_child_identity_consistent",
      sel["selected"]["same257"]["child_params_sha256"] ==
      sr["child_params_sha256"] == sp["child_params_sha256"] ==
      recon["child_params_sha256"] == final["model_identity"]["same257"],
      {"child_params_sha256": sr["child_params_sha256"]})
check("scan_test_identity_consistent", sr["test_content_sha256"] ==
      sp["test_content_sha256"] == recon["test_content_sha256"] ==
      final["same257_live_readout"]["test_content_sha256"],
      {"test_content_sha256": sr["test_content_sha256"]})
expected_rows = [256] * 10 + [8] + [256] * 3 + [232]
check("scan_readout_ledger_has_complete_pairs",
      len(ledger) == 30 and all(
          ledger[2*i]["event"] == "begin" and
          ledger[2*i+1]["event"] == "complete" and
          ledger[2*i]["rows"] == ledger[2*i+1]["rows"] == rows and
          ledger[2*i+1]["counts"]["forward_completed"] == i+1
          for i, rows in enumerate(expected_rows)),
      {"pairs": 15, "new_rows": 2568, "old_rows": 1000})
check("scan_readout_final_counts_match_ledger",
      ledger[-1]["counts"] == sr["counts"] and
      sr["counts"]["rows_completed"] == sum(expected_rows) == 3568 and
      sr["counts"]["forward_completed"] == 15 and
      sr["counts"]["base_forward_calls"] == sr["counts"]["gradient_calls"] ==
      sr["counts"]["optimizer_steps"] == 0,
      sr["counts"])
check("scan_readout_result_preserved_in_final", sr == final["same257_live_readout"],
      {"no_recalculation_of_predictions": True})
check("scan_three_base_selections_use_cache",
      all(v["new_full_test_model_forward_claimed"] is False and
          v["reused_prior_exact_model_and_test_identity"] is True
          for v in final["official_selected_procedures"].values()),
      {"fresh_full_readouts_for_three_base_selections": 0})
check("scan_unequal_norm_explicit", geometry["same_coordinate_set"] is True and
      geometry["matched_edit_magnitude"] is False and
      geometry["direct_l2"] != geometry["bp_l2"],
      {"direct_l2": geometry["direct_l2"], "bp_l2": geometry["bp_l2"],
       "delta_cosine": geometry["delta_cosine"]})

result = {
    "schema": "saved_research_record_consistency_review_v1",
    "fixed_ref": "dc6deeb06c42da6d304a80c97817fe3ef43f577a",
    "reviewer_scope": "Read saved JSON/JSONL and compare counters, identities and selection arithmetic only.",
    "scientific_execution_count": 0,
    "model_forward_count": 0,
    "gradient_count": 0,
    "optimizer_step_count": 0,
    "compiler_or_rust_test_count": 0,
    "independent_binary_weight_or_prediction_recalculation": False,
    "does_not_authenticate_remote_scheduler_or_paper_claims": True,
    "checks": CHECKS,
    "check_count": len(CHECKS),
    "all_saved_record_checks_passed": True,
    "inputs": INPUTS,
}
target = HERE / "EVIDENCE_CROSSCHECK_V1.json"
with target.open("x", encoding="utf-8") as out:
    json.dump(result, out, ensure_ascii=False, sort_keys=True, indent=2)
    out.write("\n")
print(json.dumps({"path": str(target), "checks": len(CHECKS),
                  "bytes": target.stat().st_size,
                  "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}))
