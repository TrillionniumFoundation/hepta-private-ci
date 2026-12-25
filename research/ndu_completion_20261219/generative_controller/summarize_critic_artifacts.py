"""Publish compact identities and every candidate without opening scoring labels."""
import csv
import json
from pathlib import Path

from freeze_decisions import HERE, read, sha, write


def main():
    out = HERE / "actual_review_v1"
    out.mkdir(exist_ok=False)
    suite, suite_id = read(HERE / "actual_fit_v1/CRITICS.json")
    decisions, decisions_id = read(HERE / "actual_decisions_v1/TEST_DECISIONS.json")
    gate, gate_id = read(HERE / "actual_fit_v1/ONLINE_GATE.json")
    selected = {row["candidate"] for row in suite["selected"].values()}
    candidate_fields = ("candidate", "method", "variant", "eta", "regularization", "selected",
                        "calibration_net_ce", "calibration_refinements", "stop_gradient_norm",
                        "refine_gradient_norm", "stop_objective", "refine_objective")
    with (out / "ALL_CANDIDATES.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=candidate_fields)
        writer.writeheader()
        for key, row in sorted(suite["candidates"].items()):
            value = {field: row[field] for field in ("method", "variant", "eta", "regularization", "calibration_net_ce")}
            value.update(candidate=key, selected=key in selected,
                         calibration_refinements=sum(d["action"] == "refine" for d in row["calibration_decisions"]))
            for action in ("stop", "refine"):
                for field in ("gradient_norm", "objective"):
                    value[action + "_" + field] = row["heads"][action][field]
            writer.writerow(value)
    write(out / "ALL_SELECTED_FAMILIES.json", suite["selected"])
    fields = ("policy", "kind", "eta", "variant", "packets", "initial", "refine", "copy",
              "counterfactual_prefix_calls", "counterfactual_prefix_output_tokens")
    with (out / "ALL_TEST_DECISION_COUNTS.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for name, policy in sorted(decisions["policies"].items()):
            rows = policy["rows"]
            value = {field: policy[field] for field in ("kind", "eta", "variant")}
            value.update(policy=name, packets=len(rows),
                         **{action: sum(r["selected_action"] == action for r in rows) for action in ("initial", "refine", "copy")},
                         counterfactual_prefix_calls=sum(r["trace_cost"]["call_count"] for r in rows),
                         counterfactual_prefix_output_tokens=sum(r["trace_cost"]["output_token_count"] for r in rows))
            writer.writerow(value)
    write(out / "SUMMARY.json", {
        "schema": "hepta.ndu.actual-critic-artifact-review.v1",
        "implementation_commit": "d014fb09db7b343b37bb929e0ae13965861287e1",
        "critics": suite_id, "decisions": decisions_id, "online_gate": gate_id,
        "candidate_count": len(suite["candidates"]), "selected_family_count": len(suite["selected"]),
        "test_policy_count": len(decisions["policies"]), "packets_per_test_policy": 32,
        "primary_family": gate["family"], "primary_regularization_selected_by_calibration": gate["regularization"],
        "train_participants": suite["train_participants"], "calibration_participants": suite["calibration_participants"],
        "all_candidate_rates_and_regularizations_retained": True,
        "calibration_cost_includes_initial_tokens": True,
        "sealed_targets_read": False, "test_quality_metrics_computed": False,
        "test_decision_costs_are_counterfactual_prefix_replay": True,
        "actual_online_execution_measured_in_this_result": False,
        "decoder_training_calls": 0, "numerical_diagnostics_are_strict_real_bounds": False,
        "source_sha256": sha(Path(__file__).read_bytes())})
    paths = [path for name in ("actual_fit_v1", "actual_decisions_v1", "actual_execution_v1", "actual_review_v1")
             for path in sorted((HERE / name).iterdir()) if path.is_file()]
    manifest = {"schema": "hepta.ndu.actual-critic-complete-artifact-manifest.v1",
                "sealed_targets_included": False,
                "files": [{"name": str(path.relative_to(HERE)), "bytes": path.stat().st_size,
                           "sha256": sha(path.read_bytes())} for path in paths]}
    write(out / "ORIGINAL_ARTIFACT_MANIFEST.json", manifest)


if __name__ == "__main__":
    main()
