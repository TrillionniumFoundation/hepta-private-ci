"""Score fresh raw online policies only after all target-free admission gates."""
import argparse
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from freeze_decisions import COSTS, need, write
from score_decisions import ce, text_metrics
from .contracts import CORE, read_labels, source_identities
from .online_admission import load_evidence
from .online_cluster_summary import read_reporting_plan, summarize
from .online_semantics import POLICIES
from .predict import DIAGNOSTICS

RATES = (F(0), F(1, 256), F(1, 64))
QUALITY_FIELDS = ("legacy_byte_edit_quality", "unicode_character_edit_quality",
                  "missing_character_accuracy", "known_character_accuracy")
SOURCE_NAMES = tuple(CORE) + ("freeze_decisions.py", "score_decisions.py", "cluster_summary.py",
    *tuple("constrained_controller/" + name for name in ("contracts.py", "artifact_io.py", "tokenizer_evidence.py",
        "data.py", "predict.py", "online_record_io.py", "online_semantics.py", "online_reconcile.py",
        "online_headers.py", "online_admission.py", "online_cluster_summary.py", "score_online.py")))


def evaluate(admitted, targets, participants):
    """Pure aggregation over fixed raw choices; no model, fit or file operations."""
    need(targets["experimental_split"] == "sealed_test", "raw online scoring split")
    mapping = {row["packet_index"]: row for row in targets["packets"]}
    need(len(targets["packets"]) == len(mapping) == 32 and set(mapping) == set(range(64, 96)), "raw online target coverage")
    need(sorted({row["participant_id"] for row in mapping.values()}) == sorted(participants), "fixed raw online participants")
    groups = {"all_sealed_test": sorted(mapping), **{person: sorted(i for i, row in mapping.items()
              if row["participant_id"] == person) for person in participants}}
    need(len(participants) == 4 and all(len(groups[p]) == 8 for p in participants), "four participant clusters of eight")
    need(set(admitted["policies"]) == set(POLICIES), "all three fresh raw policies")
    results, indexed = {}, {}
    for policy in POLICIES:
        rows = {row["packet_index"]: row for row in admitted["policies"][policy]}
        need(len(admitted["policies"][policy]) == len(rows) == 32 and set(rows) == set(mapping), "raw policy coverage")
        indexed[policy] = rows
        metrics = {i: text_metrics(row["selected_text"], mapping[i]["target_text"], row["damaged_text"])
                   for i, row in rows.items()}
        summaries = {}
        for group, indices in groups.items():
            values = [metrics[i] for i in indices]
            qualities = [F(value["legacy_byte_edit_quality"]) for value in values]
            tokens = [rows[i]["actual_cost"]["output_token_count"] for i in indices]
            summaries[group] = {"packets": len(indices), "exact_captions": sum(value["exact"] for value in values),
                "legacy_text_valid_count": sum(value["legacy_text_valid"] for value in values),
                "mean_quality": {key: str(sum(F(value[key]) for value in values) / len(values)) for key in QUALITY_FIELDS},
                "selected_refinements": sum(rows[i]["selected_action"] == "refine" for i in indices),
                "actual_call_cost_total": {key: sum(rows[i]["actual_cost"][key] for i in indices) for key in ("call_count",) + COSTS},
                "actual_call_diagnostics": {key: sum(rows[i]["actual_call_diagnostics"][key] for i in indices) for key in DIAGNOSTICS},
                "control_compute_wall_seconds": sum(rows[i]["control_compute_wall_seconds"] for i in indices),
                "policy_elapsed_before_receipt_write_seconds": sum(rows[i]["policy_elapsed_before_receipt_write_seconds"] for i in indices),
                "empirical_net_ce_rho_1": {str(rate): ce(qualities, tokens, rate) for rate in RATES}}
        results[policy] = {"variant": "raw", "groups": summaries,
                           "quality_by_packet": {str(i): metric for i, metric in metrics.items()}}
    paired = []
    for first, second in combinations(POLICIES, 2):
        a, b = indexed[first], indexed[second]
        paired.append({"first": first, "second": second, "groups": {group: {
            "packets": len(indices),
            "identical_initial_raw_texts": sum(a[i]["initial_raw_text_sha256"] == b[i]["initial_raw_text_sha256"] for i in indices),
            "identical_initial_token_sequences": sum(a[i]["initial_output_token_ids"] == b[i]["initial_output_token_ids"] for i in indices),
            "identical_selected_texts": sum(a[i]["selected_text"] == b[i]["selected_text"] for i in indices)}
            for group, indices in groups.items()}})
    return {"schema": "hepta.ndu.actual-raw-constrained-online-scores.v1", "policies": results,
        "participants": sorted(participants), "actual_batch": admitted["actual_batch"],
        "between_policy_same_seed_output_comparison": paired, "all_declared_policies_and_rates_retained": True,
        "rates": [str(rate) for rate in RATES], "rho": "1", "primary_regularization": admitted["primary_regularization"],
        "winner_selected": False, "counterfactual_prefix_replay": False, "actual_online_policy_execution": True,
        "each_policy_initial_was_generated_fresh": True, "raw_outputs_postprocessed": False,
        "setup_shared_and_not_arbitrarily_allocated": True, "policy_wall_excludes_its_own_final_receipt_write": True,
        "control_and_observation_walls_are_nested_diagnostics": True, "descriptive_fixed_cohort_only": True,
        "independent_participant_clusters": 4, "population_confidence_claim": False,
        "bootstrap_or_significance_testing": False, "decoder_training_calls": 0, "foundation_model_training_claim": False,
        "feature_uncertainty_is_calibrated_posterior": False, "semantic_video_alignment_validated": False,
        "public_pretraining_contamination_known": False, "source_license": "CC BY-NC 4.0",
        "ce_arithmetic": "80-digit evaluation, 18 significant digits displayed; no strict rounding enclosure"}


def main():
    parser = argparse.ArgumentParser()
    for name in ("artifacts", "bundle", "selection-manifest", "targets", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    attempted, labels_read, score_written = False, False, False
    identities = {}
    try:
        reporting, identities["reporting_plan"] = read_reporting_plan()
        source_ids = source_identities(SOURCE_NAMES)
        admitted, selection, evidence_ids = load_evidence(args.artifacts, args.bundle, args.selection_manifest)
        identities.update(evidence_ids)
        need(selection["participants"]["sealed_test"] == reporting["participants"], "fixed reporting participants")
        write(args.out / "ADMISSION_PASSED.json", {"passed": True, "sealed_targets_read": False,
            "input_artifacts": identities, "source_sha256": source_ids, **admitted})
        # First and only sealed-label read follows all byte, raw, ticket, choice and cost admission.
        attempted = True
        targets, identities["targets"] = read_labels(args.targets, "sealed_test", selection)
        labels_read = True
        result = evaluate(admitted, targets, reporting["participants"])
        clusters = summarize(result, reporting)
        result.update(input_artifacts=identities, source_sha256=source_ids,
                      sealed_targets_read_after_complete_admission=True)
        clusters.update(input_artifacts=identities, source_sha256=source_ids)
        write(args.out / "ONLINE_SCORES.json", result)
        score_written = True
        write(args.out / "FOUR_CLUSTER_SUMMARY.json", clusters)
    except Exception as error:
        write(args.out / "SCORING_FAILURE.json", {"type": type(error).__name__, "error": str(error),
            "input_artifacts": identities, "sealed_target_access_attempted": attempted,
            "sealed_targets_read": True if labels_read else (None if attempted else False),
            "score_artifact_written": score_written, "full_scoring_pipeline_completed": False,
            "failed_physical_cost_assumed_zero": False})
        raise


if __name__ == "__main__":
    main()
