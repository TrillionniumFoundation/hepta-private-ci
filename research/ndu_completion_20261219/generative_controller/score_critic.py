"""Read sealed labels only after critic weights and every test output are fixed."""
import argparse
from fractions import Fraction as F
from pathlib import Path

from critic import CRITIC_PLAN_SHA256
from critic_data import SPLITS
from freeze_decisions import COSTS, HERE, need, read, sha, write
from score_decisions import ce, text_metrics

RATES = (F(0), F(1, 256), F(1, 64))


def evaluate(decisions, targets):
    need(targets["experimental_split"] == "sealed_test", "sealed scoring split")
    mapping = {row["packet_index"]: row for row in targets["packets"]}
    need(len(targets["packets"]) == 32 and set(mapping) == SPLITS["sealed_test"], "test target coverage")
    participants = sorted({row["participant_id"] for row in mapping.values()})
    need(len(participants) == 4, "four frozen test participants")
    groups = {"all_sealed_test": sorted(mapping), **{person: sorted(i for i, row in mapping.items() if row["participant_id"] == person) for person in participants}}
    results = {}
    for name, policy in decisions["policies"].items():
        rows = {row["packet_index"]: row for row in policy["rows"]}
        need(len(policy["rows"]) == 32 and set(rows) == set(mapping), "test decision coverage")
        metrics = {}
        for index, row in rows.items():
            need(sha(row["selected_text"].encode()) == row["selected_text_sha256"], "selected test output identity")
            metrics[index] = text_metrics(row["selected_text"], mapping[index]["target_text"], row["damaged_text"])
        summary = {}
        for group, indices in groups.items():
            values = [metrics[index] for index in indices]
            quality = [F(value["legacy_byte_edit_quality"]) for value in values]
            tokens = [rows[index]["trace_cost"]["output_token_count"] for index in indices]
            summary[group] = {"packets": len(indices), "exact_captions": sum(value["exact"] for value in values),
                              "legacy_text_valid_count": sum(value["legacy_text_valid"] for value in values),
                              "mean_quality": {key: str(sum(F(value[key]) for value in values)/len(values)) for key in
                                               ("legacy_byte_edit_quality", "unicode_character_edit_quality", "missing_character_accuracy", "known_character_accuracy")},
                              "selected_refinements": sum(rows[index]["selected_action"] == "refine" for index in indices),
                              "trace_cost_total": {key: sum(rows[index]["trace_cost"][key] for index in indices) for key in ("call_count",)+COSTS},
                              "empirical_net_ce_rho_1": {str(rate): ce(quality, tokens, rate) for rate in RATES}}
        results[name] = {"kind": policy["kind"], "eta": policy["eta"], "variant": policy["variant"],
                         "groups": summary, "quality_by_packet": {str(i): q for i, q in metrics.items()}}
    return {"schema": "hepta.ndu.sealed-critic-prefix-scores.v1", "policies": results, "participants": participants,
            "actual_batch": decisions["actual_batch"], "all_declared_rates_retained": True, "winner_selected": False,
            "counterfactual_prefix_replay": True, "actual_online_latency_measured": False,
            "semantic_video_alignment_validated": False, "public_pretraining_contamination_known": False,
            "ce_arithmetic": "80-digit evaluation, 18 significant digits displayed; no strict rounding enclosure"}


def main():
    parser = argparse.ArgumentParser()
    for name in ("critics", "critics-fixed", "decisions", "decisions-fixed", "selection-manifest", "targets", "out"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    need(not args.out.exists(), "refuse score overwrite")
    suite, suite_id = read(args.critics)
    weights_fixed, weights_id = read(args.critics_fixed)
    decisions, decisions_id = read(args.decisions)
    decisions_fixed, fixed_id = read(args.decisions_fixed)
    need(weights_fixed["critic_sha256"] == suite_id["sha256"] == decisions_fixed["critics_sha256"], "critic identities")
    need(weights_fixed["critic_plan_sha256"] == CRITIC_PLAN_SHA256, "frozen critic plan")
    need(decisions_fixed["decisions_sha256"] == decisions_id["sha256"], "test decisions not fixed")
    need(weights_fixed["sealed_targets_read"] is False and decisions_fixed["sealed_targets_read"] is False
         and decisions["sealed_targets_read"] is False and suite["sealed_targets_read"] is False, "target access order declarations")
    need(args.targets.name == "TARGETS_sealed_test.json", "test label role")
    selection, selection_id = read(args.selection_manifest)
    # First and only sealed-label read in the full fit -> decision -> score pipeline.
    targets, target_id = read(args.targets)
    expected = next(item for item in selection["artifacts"] if item["name"] == "scoring_only/TARGETS_sealed_test.json")
    need((expected["sha256"], expected["bytes"]) == (target_id["sha256"], target_id["bytes"]), "selected sealed target identity")
    result = evaluate(decisions, targets)
    result["input_artifacts"] = {"critics": suite_id, "critics_fixed": weights_id, "decisions": decisions_id,
                                 "decisions_fixed": fixed_id, "selection_manifest": selection_id, "targets": target_id}
    result["sealed_targets_read_after_frozen_artifact_checks"] = True
    result["source_sha256"] = sha(Path(__file__).read_bytes())
    write(args.out, result)


if __name__ == "__main__":
    main()
