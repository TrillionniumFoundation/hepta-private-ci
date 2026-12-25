"""Score all three online policies only after complete target-free admission."""
import argparse
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from freeze_decisions import COSTS, HERE, need, read, sha, write
from online_admission import POLICIES, load_evidence
from score_decisions import ce, text_metrics

RATES = (F(0), F(1, 256), F(1, 64))


def evaluate(admitted, targets, participants):
    need(targets["experimental_split"] == "sealed_test", "online scoring split")
    mapping = {row["packet_index"]: row for row in targets["packets"]}
    need(len(targets["packets"]) == 32 and set(mapping) == set(range(64, 96)), "online target coverage")
    need(sorted({row["participant_id"] for row in mapping.values()}) == sorted(participants), "selected test participants")
    groups = {"all_sealed_test": sorted(mapping), **{person: sorted(i for i, row in mapping.items() if row["participant_id"] == person)
                                                   for person in participants}}
    need(len(participants) == 4 and all(len(groups[person]) == 8 for person in participants), "frozen participant quota")
    results = {}
    for policy in POLICIES:
        rows = {row["packet_index"]: row for row in admitted["policies"][policy]}
        need(set(rows) == set(mapping), "admitted online policy coverage")
        metrics = {i: text_metrics(row["selected_text"], mapping[i]["target_text"], row["damaged_text"]) for i, row in rows.items()}
        summaries = {}
        for group, indices in groups.items():
            values = [metrics[i] for i in indices]
            qualities = [F(value["legacy_byte_edit_quality"]) for value in values]
            tokens = [rows[i]["actual_cost"]["output_token_count"] for i in indices]
            summaries[group] = {
                "packets": len(indices), "exact_captions": sum(v["exact"] for v in values),
                "legacy_text_valid_count": sum(v["legacy_text_valid"] for v in values),
                "mean_quality": {key: str(sum(F(value[key]) for value in values) / len(values)) for key in
                                 ("legacy_byte_edit_quality", "unicode_character_edit_quality", "missing_character_accuracy", "known_character_accuracy")},
                "selected_refinements": sum(rows[i]["selected_action"] == "refine" for i in indices),
                "actual_call_cost_total": {key: sum(rows[i]["actual_cost"][key] for i in indices) for key in ("call_count",) + COSTS},
                "control_compute_wall_seconds": sum(rows[i]["control_compute_wall_seconds"] for i in indices),
                "policy_wall_seconds_including_evidence_writes": sum(rows[i]["policy_wall_seconds_including_evidence_writes"] for i in indices),
                "empirical_net_ce_rho_1": {str(rate): ce(qualities, tokens, rate) for rate in RATES}}
        results[policy] = {"variant": "known_projected", "groups": summaries,
                           "quality_by_packet": {str(i): value for i, value in metrics.items()}}
    paired = []
    for first, second in combinations(POLICIES, 2):
        a = {r["packet_index"]: r for r in admitted["policies"][first]}
        b = {r["packet_index"]: r for r in admitted["policies"][second]}
        paired.append({"first": first, "second": second, "packets": 32,
                       "identical_initial_raw_texts": sum(a[i]["initial_raw_text_sha256"] == b[i]["initial_raw_text_sha256"] for i in mapping),
                       "identical_initial_token_sequences": sum(a[i]["initial_output_token_ids"] == b[i]["initial_output_token_ids"] for i in mapping),
                       "identical_selected_texts": sum(a[i]["selected_text"] == b[i]["selected_text"] for i in mapping)})
    return {"schema": "hepta.ndu.actual-online-policy-scores.v1", "policies": results,
            "participants": sorted(participants), "actual_batch": admitted["actual_batch"],
            "between_policy_same_seed_output_comparison": paired, "all_declared_policies_and_rates_retained": True,
            "rates": [str(rate) for rate in RATES], "primary_regularization": admitted["primary_regularization"],
            "winner_selected": False, "counterfactual_prefix_replay": False, "actual_online_policy_execution": True,
            "each_policy_initial_was_generated_fresh": True, "setup_shared_and_not_arbitrarily_allocated": True,
            "policy_wall_includes_evidence_writes": True, "control_wall_is_separate_diagnostic_inside_policy_wall": True,
            "latency_differences_have_no_statistical_significance_claim": True, "decoder_training_calls": 0,
            "semantic_video_alignment_validated": False, "public_pretraining_contamination_known": False,
            "source_license": "CC BY-NC 4.0", "ce_arithmetic": "80-digit evaluation, 18 significant digits displayed; no strict rounding enclosure"}


def main():
    parser = argparse.ArgumentParser()
    for name in ("artifacts", "bundle", "selection-manifest", "targets", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    target_read_attempted = False
    try:
        need(args.targets.name == "TARGETS_sealed_test.json", "online target filename role")
        admitted, selection, identities = load_evidence(args.artifacts, args.bundle, args.selection_manifest)
        source_ids = {name: sha((HERE / name).read_bytes()) for name in
                      ("online_admission.py", "score_online.py", "score_decisions.py", "freeze_decisions.py")}
        write(args.out / "ADMISSION_PASSED.json", {"passed": True, "sealed_targets_read": False,
              "input_artifacts": identities, "source_sha256": source_ids, "actual_batch": admitted["actual_batch"]})
        # First and only target read: all source, input, output, decisions and cost checks passed.
        target_read_attempted = True
        targets, target_id = read(args.targets)
        expected = next(row for row in selection["artifacts"] if row["name"] == "scoring_only/TARGETS_sealed_test.json")
        need(all(target_id[key] == expected[key] for key in ("bytes", "sha256")), "selected online target identity")
        result = evaluate(admitted, targets, selection["participants"]["sealed_test"])
        result["input_artifacts"] = {**identities, "targets": target_id}
        result["source_sha256"] = source_ids
        result["sealed_targets_read_after_complete_admission"] = True
        write(args.out / "ONLINE_SCORES.json", result)
    except Exception as error:
        write(args.out / "SCORING_FAILURE.json", {"type": type(error).__name__, "error": str(error),
              "sealed_target_read_attempted": target_read_attempted, "scientific_policy_summary_produced": False,
              "failed_physical_cost_assumed_zero": False})
        raise


if __name__ == "__main__":
    main()
