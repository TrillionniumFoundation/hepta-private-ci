"""Mechanical cost-only extraction from already sealed result JSONs, no arrays."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
COST_NAME = re.compile(r"cost|seconds|rss|bytes|calls|steps|fits|svd|qr|count|equations|comparisons|multiplies|decompositions|attempted|completed|accepted|rejected|stops|touches")


def cost_fields(value, path=()):
    found = {}
    if isinstance(value, dict):
        for key, child in value.items():
            nested = path + (key,)
            if isinstance(child, (dict, list)):
                found.update(cost_fields(child, nested))
            elif COST_NAME.search(key) and (isinstance(child, (int, float, str)) or child is None):
                found["/".join(nested)] = child
    elif isinstance(value, list):
        for index, child in enumerate(value):
            if isinstance(child, (dict, list)):
                found.update(cost_fields(child, path + (str(index),)))
    return found


def main():
    stages = []
    for path in sorted(ROOT.rglob("RESULTS.json")):
        if HERE in path.parents:
            continue
        raw = path.read_bytes()
        value = json.loads(raw)
        execution = path.parent.parent / "EXECUTION.json"
        stage = {"source_path": str(path.relative_to(ROOT)), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_bytes": len(raw), "cost_fields_exactly_extracted": cost_fields(value)}
        if execution.exists():
            original = execution.read_bytes()
            stage["original_execution_sha256"] = hashlib.sha256(original).hexdigest()
            stage["original_execution"] = json.loads(original)
        stages.append(stage)
    recovery_path = HERE / "evidence_v1/functional_block_K3_metadata_recovery_v1/results/RECOVERED_RESULTS.json"
    recovery = json.loads(recovery_path.read_text())
    gradient_path = HERE / "GRADIENT_COLLECTION.json"
    gradient = json.loads(gradient_path.read_text())
    result = {"schema": "hepta.named-observability-branch-upstream-cost-ledger.v1", "stages": stages,
        "original_K3_complete_cost": recovery["original_complete_cost"], "original_K3_status": "FAILED_METADATA_EXIT_1",
        "original_K3_execution": recovery["original_execution"], "original_K3_complete_per_arm_timings": "MISSING",
        "metadata_recovery_cost": recovery["recovery_cost"], "metadata_recovery_execution": gradient["recovery_execution"],
        "final_gradient_cost": gradient["cost"], "final_gradient_execution": gradient["execution"],
        "gradient_collection_sha256": hashlib.sha256(gradient_path.read_bytes()).hexdigest(),
        "named_branch_predictive_solve_counts": {"original_fixed_heads": 16, "PCA_heads": 8, "conditional_CV": 168,
            "supervised_provisional": 48, "supervised_head_search_and_final": 168, "original_K3": 56, "total_before_K20": 464},
        "proposed_fixed_new_solve_cap": 272, "named_branch_total_if_all_complete": 736,
        "counts_exclude_diagnostic_target_SVD_and_all_earlier_baseline_training": True,
        "diagnostic_target_SVD_basis_learning_forward_QR_teacher_and_all_read_costs_remain_in_stage_records": True,
        "nested_times_and_counts_overlap_do_not_sum_blindly": True,
        "no_claim_of_global_complete_budget_or_net_benefit": True,
        "original_retired_TRAIN_execution_cost": "UNKNOWN", "colab_prior_allocation": "UNKNOWN", "kaggle_prior_resume": "403",
        "old_clock_observed": 5, "old_clock_unknown": 1, "new_target_array_reads_by_this_extractor": 0}
    with (HERE / "UPSTREAM_COST_LEDGER.json").open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({"stages": len(stages), "bytes": (HERE / "UPSTREAM_COST_LEDGER.json").stat().st_size}))


if __name__ == "__main__":
    main()
