"""Collect pinned actual JSON evidence; no model, arrays, or scientific solve."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import time


PINS = {
    "old_main": ("fd76ec1c17592e268b122d643bb0c96ee18a8dd5dd8dfb0ab873495cd7ad32e2", ["TWO_TOKEN_BOUNDARY_RESULT.json"]),
    "old_core": ("de95827ef0950d9d505b5e51583df9fee9ba2779744c2bdc79ab5c0055638978", ["BOUNDARY_CORE_RESULT.json", "TWO_TOKEN_BOUNDARY_CORE_RESULT.json"]),
    "old_outer": ("9ca3fa484ad0af0658862f6461fb310d194a69919a3043c7e110b1e0ba283e73", ["OUTER_RESULT.json", "TWO_TOKEN_BOUNDARY_OUTER_RESULT.json"]),
    "old_launch": ("65947e714ccbbc39f12127ab45c313ab3c774ba1a11d3af58430f12d702fe6a3", ["LAUNCH_RESULT.json", "TWO_TOKEN_BOUNDARY_LAUNCH_RESULT.json"]),
    "protected_main": ("19982508a8154f933959bd72b3d0849d33525ac17ca0479586c6ebfe7a5ab212", ["TWO_TOKEN_PROTECTED_BOUNDARY_RESULT.json"]),
    "protected_core": ("c393b7cf34ac43dbc66239dfd9dc6e982d47e5ff68ab95f8a7c71a83ade20f63", ["PROTECTED_BOUNDARY_CORE_RESULT.json", "TWO_TOKEN_PROTECTED_BOUNDARY_CORE_RESULT.json"]),
    "protected_outer": ("baf803549ea9e28c2209c4f7702acf9683c95d0077adfbec46ee81d797874f9d", ["OUTER_RESULT.json", "TWO_TOKEN_PROTECTED_BOUNDARY_OUTER_RESULT.json"]),
    "protected_launch": ("c4232be3566590e2a62639fe3525d77a91dc2fc994b4f736a6f19a67db6cc085", ["LAUNCH_RESULT.json", "TWO_TOKEN_PROTECTED_BOUNDARY_LAUNCH_RESULT.json"]),
    "intent": ("3219baecab91478b382526079a1e4782c1e63b2e7df30bdf606f2b2f496e3ab7", ["FIRST_SCIENTIFIC_INTENT.json", "TWO_TOKEN_PROTECTED_BOUNDARY_FIRST_SCIENTIFIC_INTENT.json"]),
}
PARENT_SHA = "05e0a519073cb098d09d86a130d6aa6f58d6fe1aef3551265a479c9af13017a2"
FREEZE_SHA = "9cab7d8be6994e7e42ba4175156661d513283d948beef529fbe920173159281d"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-15)


def load_sources(old_dir, protected_dir):
    data, identities = {}, {}
    for key, (expected, names) in PINS.items():
        directory = old_dir if key.startswith("old_") else protected_dir
        candidates = [directory / name for name in names if (directory / name).is_file()]
        need(bool(candidates), "Missing pinned JSON: " + key)
        raw = candidates[0].read_bytes()
        need(hashlib.sha256(raw).hexdigest() == expected, "JSON SHA mismatch: " + key)
        data[key] = json.loads(raw)
        identities[key] = {"filename": candidates[0].name, "bytes": len(raw), "sha256": expected}
    return data, identities


def validate_run(main, core, outer, launcher, identities, prefix):
    need(main["core_result_artifact"]["sha256"] == identities[prefix + "_core"]["sha256"], "Core chain mismatch")
    need(outer["result_sha256"] == identities[prefix + "_main"]["sha256"], "Outer chain mismatch")
    need(outer["result_bytes"] == identities[prefix + "_main"]["bytes"], "Outer byte count mismatch")
    need(main["source_manifest_sha256"] == outer["source_manifest_sha256"] == launcher["source_manifest_sha256"], "Source-freeze chain mismatch")
    for field, value in main["summary"].items():
        need(core[field] == value, "Main/core summary differs: " + field)
    for field in ["complete", "protocol_completed", "target_boundary_solved", "parent_restored"]:
        need(main[field] is True and core[field] is True and outer[field] is True, field)
    need(core["parent_parameter_buffer_sha256"] == core["restored_parameter_buffer_sha256"] == PARENT_SHA, "Parent SHA mismatch")
    identity = core["full_identity_metadata"]
    need(identity["canonical_parameter_tensors"] == 76 and identity["canonical_parameter_elements"] == 14067712 and identity["buffer_tensors"] == 1, "Full state extent differs")
    need(identity["full_parameter_buffer_sha256"] == PARENT_SHA, "Identity parent mismatch")
    need(len(identity["restorations"]) == 1 and all(r["verified"] and not r["errors"] and r["full_parameter_buffer_sha256"] == PARENT_SHA for r in identity["restorations"]), "Restoration incomplete")
    need(len(core["candidate_state_checks"]) == 4 and all(r["verified"] and r["full_parameter_buffer_sha256"] == core["installation"]["installed_parameter_buffer_sha256"] for r in core["candidate_state_checks"]), "Candidate state guard differs")
    row_identity = core["installation"]["row_identity"]
    need(row_identity["parent_head_sha256"] == row_identity["restored_parent_head_sha256"], "Head restoration differs")
    need(launcher["child_returncode"] == outer["execution"]["returncode"] == 0, "Nonzero child exit")
    need(outer["execution"]["owned_process_group_stopped"] is True, "Owned group not stopped")
    need(core["generated_tokens"] == [285, 0] and core["stopped_on_newly_emitted_eos"], "Incomplete target trajectory")
    for step in core["greedy_steps"]:
        need(step["target_is_argmax"] and step["target_margin"] >= 0.5, "Target gate failed")
        need(step["target_logit"] - step["maximum_competitor_logit"] == step["target_margin"], "Margin algebra differs")
    counts = core["forward_counts"]
    need(all(counts[k] == 6 for k in ["calls_started", "calls_completed", "model_invocations_started", "model_invocations_returned"]), "Forward count differs")
    need(counts["prompts_started"] == counts["prompts_completed"] == 36, "Prompt count differs")
    need(counts["input_token_visits_started"] == counts["input_token_visits_completed"] == 4610, "Token visit count differs")
    need(core["construction"]["linear_solves_started"] == core["construction"]["linear_solves_completed"] == 1, "Solve count differs")
    need(core["counts"]["candidate_installations_started"] == core["counts"]["candidate_installations_completed"] == 1, "Installation count differs")
    need(core["counts"]["new_jvp_calls"] == core["counts"]["new_reverse_autograd_calls"] == 0, "New derivative work recorded")
    need(not core["counts"]["original_full_parameter_J_loaded"], "Original J was loaded")
    need(main["loader_counts"]["actual_internal_probes"]["backbone_calls"] == 2, "Loader probe count differs")
    need(all(not main[k] for k in ["model_files_modified", "fresh_holdout_claim", "training_acceleration_claim", "historical_weight_recovery_claim", "whole_model_global_optimum_claim", "old_logprob_success_inferred", "old_logprob_tolerance_changed", "decentralized_execution_claim"]), "Scope changed")


def panel_rows(old, protected):
    need(old["parent_protection_metrics"] == protected["parent_protection_metrics"], "Parent panel summaries differ")
    before = old["parent_protection_metrics"]["rows"]
    old_after, new_after = old["candidate_protection_metrics"]["rows"], protected["candidate_protection_metrics"]["rows"]
    need(len(before) == len(old_after) == len(new_after) == 16, "Panel rows differ")
    rows = []
    for index, (parent, previous, current) in enumerate(zip(before, old_after, new_after)):
        need(parent["row"] == previous["row"] == current["row"] == index, "Panel ordering differs")
        for item in [previous, current]:
            need(item["label"] == parent["label"] and item["old_winner"] == parent["top1"], "Panel identity differs")
            need(item["nll"] - parent["nll"] == item["nll_change"], "Row NLL algebra differs")
            need((item["top1"] != parent["top1"]) == item["top1_changed"], "Row top1 flag differs")
        rows.append({"row": index, "label": parent["label"], "parent_top1": parent["top1"], "parent_nll": parent["nll"],
            "parent_old_winner_margin": parent["old_winner_margin"], "old_top1": previous["top1"],
            "old_top1_changed": previous["top1_changed"], "old_nll": previous["nll"], "old_nll_change": previous["nll_change"],
            "old_old_winner_margin": previous["old_winner_margin"], "old_eos_top1": previous["eos_top1"],
            "protected_top1": current["top1"], "protected_top1_changed": current["top1_changed"],
            "protected_nll": current["nll"], "protected_nll_change": current["nll_change"],
            "protected_old_winner_margin": current["old_winner_margin"], "protected_eos_top1": current["eos_top1"],
            "protected_max_abs_logit_drift": current["full_vocabulary_max_abs_logit_drift"],
            "protected_max_drift_token": current["maximum_drift_token"]})
    need([r["row"] for r in rows if r["old_top1_changed"]] == [12], "Old failed protection was lost")
    need(not any(r["protected_top1_changed"] for r in rows), "New top1 gate differs")
    assessment = protected["protection_assessment"]
    need(assessment["all_vocabulary_entries_compared"] == 16 * 50304, "Full vocabulary extent differs")
    need(max(r["protected_max_abs_logit_drift"] for r in rows) == assessment["full_vocabulary_max_abs_logit_drift"], "Drift aggregate differs")
    need(max(abs(r["protected_nll_change"]) for r in rows) == assessment["maximum_absolute_nll_change"], "NLL aggregate differs")
    need(close(math.fsum(r["protected_nll_change"] for r in rows) / 16, assessment["mean_nll_change"]), "Mean delta differs")
    need(assessment["registered_logit_drift_limit"] == 1e-5 and assessment["registered_nll_consistency_limit"] == 2e-5, "Registered limits changed")
    need(assessment["full_vocabulary_max_abs_logit_drift"] <= 1e-5 and assessment["maximum_absolute_nll_change"] <= 2e-5, "Actual protection limit exceeded")
    need(all(assessment["gates"].values()) and not assessment["directed_rounding_certificate"], "Protection scope differs")
    return rows


def extract_run(main, core, outer, launcher, name, equality_rows):
    construction, install = core["construction"], core["installation"]
    parent, candidate = core["parent_protection_metrics"], core["candidate_protection_metrics"]
    return {"run": name, "equality_rows": equality_rows, "target_boundary_solved": core["target_boundary_solved"],
        "top1_preserved_count": 16 - candidate["top1_changed_count"], "top1_changed_count": candidate["top1_changed_count"],
        "parent_mean_nll": parent["mean_nll"], "candidate_mean_nll": candidate["mean_nll"],
        "mean_nll_difference": candidate["mean_nll"] - parent["mean_nll"],
        "maximum_absolute_nll_change": max(abs(r["nll_change"]) for r in candidate["rows"]),
        "candidate_eos_top1_count": candidate["eos_top1_count"], "gram_condition": construction["gram_condition"],
        "proposal_frobenius": construction["proposal_frobenius"], "proposal_energy": construction["numerical_energy"],
        "proposal_total_equality_residual": construction["equality_residual_norm"],
        "proposal_residual_limit": construction["equality_residual_threshold"],
        "installed_total_equality_residual": install["effective_equality_residual_frobenius"],
        "installation_error_frobenius": install["installation_error_frobenius"],
        "effective_delta_frobenius": install["effective_delta_frobenius"], "changed_weight_words": install["changed_word_count"],
        "construction_wall_seconds": core["phase_cost"]["construction_F64_readout_gram_directsolve"]["wall_seconds"],
        "main_before_final_json_wall_seconds": main["cost_before_final_result"]["wall_seconds"],
        "launcher_wall_seconds": launcher["wall_seconds"], "outer_wall_seconds": outer["wall_seconds"],
        "ordinary_forwards": main["counts"]["ordinary_forwards"], "ordinary_prompts": main["counts"]["ordinary_prompts"],
        "ordinary_input_token_visits": main["counts"]["ordinary_input_token_visits"],
        "parent_restored": core["parent_restored"], "direct_solves": construction["linear_solves_completed"]}


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    for flag in ["old-dir", "protected-dir", "out"]:
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    data, identities = load_sources(args.old_dir, args.protected_dir)
    for prefix in ["old", "protected"]:
        validate_run(*(data[prefix + "_" + k] for k in ["main", "core", "outer", "launch"]), identities, prefix)
    new, old, intent = data["protected_core"], data["old_core"], data["intent"]
    need(data["protected_main"]["source_manifest_sha256"] == intent["source_freeze_sha256"] == FREEZE_SHA, "Protected freeze differs")
    need(data["protected_main"]["predecessor_unprotected_result_sha256"] == PINS["old_main"][0], "Predecessor mismatch")
    need(intent["isolated_speed_benchmark"] is False and intent["concurrent_physical_v7"]["observed_returncode"] is None, "Concurrency caveat lost")
    need(new["joint_boundary_solved"] is True and old["protected_top1_preserved"] is False, "Registered success/failure changed")
    for field in ["joint_boundary_solved", "protected_boundary_solved", "protected_logit_drift_passed", "protected_top1_preserved", "protected_nll_consistency_passed"]:
        need(all(data["protected_" + layer][field] is True for layer in ["main", "core", "outer"]), "Protected flag chain differs: " + field)
    construction = new["construction"]
    eigenvalues = construction["gram_eigenvalues"]
    need(len(eigenvalues) == 18 and all(math.isfinite(x) and x > 0 for x in eigenvalues), "Numerical Gram positivity differs")
    need(close(max(eigenvalues) / min(eigenvalues), construction["gram_condition"]) and construction["gram_condition"] <= 1e8, "Gram condition gate differs")
    need(construction["equality_residual_norm"] <= construction["equality_residual_threshold"], "Proposal residual gate differs")
    rows = panel_rows(old, new)
    runs = [extract_run(*(data[prefix + "_" + k] for k in ["main", "core", "outer", "launch"]), prefix, count)
            for prefix, count in [("old", 2), ("protected", 18)]]
    steps = [{"run": prefix, "step": i + 1, **step} for prefix in ["old", "protected"]
             for i, step in enumerate(data[prefix + "_core"]["greedy_steps"])]
    timings = [{"run": run["run"], "scope": scope, "wall_seconds": run[key], "nested_not_additive": True,
                "speed_comparison_qualified": False} for run in runs for scope, key in [
                    ("Outer whole invocation", "outer_wall_seconds"), ("Launcher including ML subprocess", "launcher_wall_seconds"),
                    ("Scientific main before final JSON", "main_before_final_json_wall_seconds"),
                    ("F64 full-vocabulary readout + Gram + solve", "construction_wall_seconds")]]
    plot = {"schema": "pft.two-token-protected-boundary.actual-plot-data.v1", "sources": identities,
        "runs": runs, "target_steps": steps, "protection_rows": rows, "timing_scopes": timings,
        "protected_protection_assessment": {k: v for k, v in new["protection_assessment"].items() if k != "metrics"},
        "protected_construction": new["construction"], "protected_installation": new["installation"],
        "protected_counts": data["protected_main"]["counts"], "protected_loader_counts": data["protected_main"]["loader_counts"],
        "protected_identity": {k: v for k, v in new["full_identity_metadata"].items() if k != "aliases"},
        "protected_forward_stages": new["forward_counts"]["stages"],
        "parent_parameter_buffer_sha256": PARENT_SHA, "concurrent_physical_v7": intent["concurrent_physical_v7"],
        "isolated_speed_benchmark": False, "all_16_rows_retained_in_original_order": True,
        "fresh_holdout": False, "scientific_model_executed_here": False, "new_scientific_solve": False,
        "raw_array_recomputation_performed_here": False, "independent_actual_review_claimed_here": False,
        "old_full_vocabulary_drift_not_in_used_JSON": True}
    args.out.mkdir(parents=True, exist_ok=False)
    write_json(args.out / "PLOT_DATA.json", plot)
    write_csv(args.out / "run_comparison.csv", runs)
    write_csv(args.out / "protection_rows.csv", rows)
    write_csv(args.out / "target_steps.csv", steps)
    write_csv(args.out / "timing_scopes.csv", timings)
    checks = {"schema": "pft.two-token-protected-boundary.author-json-checks.v1", "sources": identities,
        "all_9_source_SHA_pins_verified": True, "main_core_outer_chains_verified": True,
        "registered_numeric_gates_recomputed_from_JSON": True,
        "all_16_row_NLL_top1_and_reported_drift_aggregates_checked": True,
        "restoration_and_4_candidate_guard_receipts_checked": True, "6_36_4610_counts_checked": True,
        "old_protection_failure_preserved": True, "scope": "JSON identity, algebra and receipt checks only",
        "raw_array_independent_review": "Separate reviewer; no completion claim here",
        "new_model_or_solve": False, "wall_seconds": time.perf_counter() - wall,
        "cpu_seconds": time.process_time() - cpu, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    write_json(args.out / "AUTHOR_RECOMPUTATION.json", checks)
    print(json.dumps({"output": str(args.out), "sources": len(identities), "rows": len(rows), "new_model_or_solve": False}))


if __name__ == "__main__":
    main()
