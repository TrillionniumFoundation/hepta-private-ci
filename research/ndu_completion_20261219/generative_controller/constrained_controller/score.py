"""Isolated scoring after every source, physical record, weight and decision check."""
import argparse
from pathlib import Path

from freeze_decisions import need, sha, write
from score_critic import evaluate as evaluate_metrics
from .contracts import load_frozen_critics, read_labels, read_plan
from .data import load_cohort
from .predict import DIAGNOSTICS, validate_decisions


def evaluate(decisions, targets, selection):
    # Pure already-labeled aggregation; no file reads and no policy or model fitting.
    people = selection["participants"]["sealed_test"]
    need(set(row["participant_id"] for row in targets["packets"]) == set(people)
         and all(sum(row["participant_id"] == person for row in targets["packets"]) == 8 for person in people), "four fixed participant clusters")
    result = evaluate_metrics(decisions, targets)
    result["schema"] = "hepta.ndu.raw-constrained-prefix-scores.v1"
    for name, policy in result["policies"].items():
        policy["feature_family"] = decisions["policies"][name]["feature_family"]
        rows = {row["packet_index"]: row for row in decisions["policies"][name]["rows"]}
        for group, summary in policy["groups"].items():
            indices = [row["packet_index"] for row in targets["packets"] if group == "all_sealed_test" or row["participant_id"] == group]
            summary["trace_diagnostics"] = {key: sum(rows[index]["trace_diagnostics"][key] for index in indices) for key in DIAGNOSTICS}
    result.update(raw_outputs_postprocessed=False, descriptive_fixed_cohort_only=True, independent_participant_clusters=4,
        population_confidence_claim=False, all_feature_families_retained=True,
        feature_uncertainty_is_calibrated_posterior=False, foundation_model_training_claim=False,
        trace_diagnostic_scope=decisions["trace_diagnostic_scope"])
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("artifacts", "bundle", "selection-manifest", "critics", "critics-fixed", "decisions", "decisions-fixed", "targets", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    identities, labels_read, labels_attempted = {}, False, False
    try:
        plan, _ = read_plan()
        packets, indexed, selection, admission = load_cohort(args.artifacts, args.bundle, args.selection_manifest)
        suite, critic_ids, _ = load_frozen_critics(args.critics, args.critics_fixed, admission, plan)
        decisions, decision_ids = validate_decisions(args.decisions, args.decisions_fixed, suite, critic_ids,
            packets, indexed, admission, plan)
        identities.update(admission["input_artifacts"], **critic_ids, **decision_ids)
        # First and only sealed-label read, after complete target-free admission and redecision.
        labels_attempted = True
        targets, identities["targets"] = read_labels(args.targets, "sealed_test", selection)
        labels_read = True
        result = evaluate(decisions, targets, selection)
        result["input_artifacts"] = identities
        result["sealed_targets_read_after_frozen_artifact_checks"] = True
        result["source_sha256"] = sha(Path(__file__).read_bytes())
        write(args.out / "SCORES.json", result)
    except Exception as error:
        write(args.out / "SCORING_FAILURE.json", {"type": type(error).__name__, "error": str(error),
            "input_artifacts": identities, "sealed_target_access_attempted": labels_attempted,
            "sealed_targets_read": True if labels_read else (None if labels_attempted else False),
            "scientific_test_result_produced": False})
        raise


if __name__ == "__main__":
    main()
