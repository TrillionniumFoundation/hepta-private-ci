"""Describe the frozen online comparison without selecting or fitting a policy."""
import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys


def digest(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def edit_distance(first, second):
    """Full-matrix reference, separate from the frozen scorer's rolling rows."""
    table = [[0] * (len(second) + 1) for _ in range(len(first) + 1)]
    for i in range(len(first) + 1):
        table[i][0] = i
    for j in range(len(second) + 1):
        table[0][j] = j
    for i in range(1, len(first) + 1):
        for j in range(1, len(second) + 1):
            table[i][j] = min(table[i - 1][j] + 1, table[i][j - 1] + 1,
                              table[i - 1][j - 1] + (first[i - 1] != second[j - 1]))
    return table[-1][-1]


def independent_ce(qualities, tokens, rate):
    # Direct exponential sum at 100 digits, without the scorer's shifted formula.
    with localcontext() as context:
        context.prec = 100
        rewards = [q - rate * n for q, n in zip(qualities, tokens)]
        moments = [(-(Decimal(r.numerator) / Decimal(r.denominator))).exp() for r in rewards]
        return format(-(sum(moments) / Decimal(len(moments))).ln(), ".18g")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--targets", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    controller = here.parent / "generative_controller"
    sys.path.insert(0, str(controller))
    from online_admission import load_evidence
    from online_v1.online_contract import POLICIES

    score_path = here / "scores/ONLINE_SCORES.json"
    score = json.loads(score_path.read_text())
    require(score["sealed_targets_read_after_complete_admission"], "no completed sealed scoring")
    require(not args.out.exists(), "refuse overwriting a paired analysis")
    sources = score["source_sha256"]
    require(all(digest(controller / name)["sha256"] == expected for name, expected in sources.items()),
            "frozen scoring source changed")
    admitted, selection, _ = load_evidence(
        here.parent / "continuation_runtime/generative_online_v1",
        controller / "online_v1/frozen_bundle_v2",
        controller / "new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json")
    require(digest(args.targets) == {k: score["input_artifacts"]["targets"][k] for k in ("bytes", "sha256")},
            "scored target identity changed")
    target_rows = json.loads(args.targets.read_text())["packets"]
    targets = {r["packet_index"]: r for r in target_rows}
    require(set(targets) == set(range(64, 96)), "paired target coverage")
    rows = {policy: {r["packet_index"]: r for r in admitted["policies"][policy]} for policy in POLICIES}
    rates = [Fraction(r) for r in score["rates"]]
    metrics_checked = 0
    for policy in POLICIES:
        for index, row in rows[policy].items():
            actual = row["selected_text"]
            target = targets[index]["target_text"]
            damaged = row["damaged_text"]
            known = [i for i in range(len(damaged)) if i % 2 == 0 or damaged[i].isspace()]
            missing = [i for i in range(len(damaged)) if i not in known]
            fitted = (actual + "_" * len(damaged))[:len(damaged)]
            raw = actual.encode("utf-8")
            expected = target.encode("utf-8")
            metrics = {
                "exact": actual == target,
                "legacy_text_valid": len(raw) <= 63,
                "legacy_byte_edit_quality": str(1 - Fraction(edit_distance(raw, expected), max(1, len(raw), len(expected)))) if len(raw) <= 63 else "0",
                "unicode_character_edit_quality": str(1 - Fraction(edit_distance(actual, target), max(1, len(actual), len(target)))),
                "known_character_accuracy": str(Fraction(sum(fitted[i] == target[i] for i in known), len(known))) if known else "1",
                "missing_character_accuracy": str(Fraction(sum(fitted[i] == target[i] for i in missing), len(missing))) if missing else "1",
            }
            require(metrics == score["policies"][policy]["quality_by_packet"][str(index)], "independent per-packet score disagreement")
            metrics_checked += 1
    groups = {"all_sealed_test": sorted(targets)}
    groups.update({person: sorted(i for i in targets if targets[i]["participant_id"] == person)
                   for person in score["participants"]})
    ce_checks = 0
    for policy in POLICIES:
        for group, indices in groups.items():
            quality = [Fraction(score["policies"][policy]["quality_by_packet"][str(i)]["legacy_byte_edit_quality"]) for i in indices]
            tokens = [rows[policy][i]["actual_cost"]["output_token_count"] for i in indices]
            for rate in rates:
                require(independent_ce(quality, tokens, rate) == score["policies"][policy]["groups"][group]["empirical_net_ce_rho_1"][str(rate)],
                        "independent CE disagreement")
                ce_checks += 1
    pairs = []
    group_pairs = []
    for first, second in combinations(POLICIES, 2):
        for index in sorted(targets):
            a, b = rows[first][index], rows[second][index]
            qa = Fraction(score["policies"][first]["quality_by_packet"][str(index)]["legacy_byte_edit_quality"])
            qb = Fraction(score["policies"][second]["quality_by_packet"][str(index)]["legacy_byte_edit_quality"])
            ta, tb = (r["actual_cost"]["output_token_count"] for r in (a, b))
            pair = {"first": first, "second": second, "packet_index": index,
                    "participant_id": targets[index]["participant_id"],
                    "first_action": a["selected_action"], "second_action": b["selected_action"],
                    "same_initial_text": a["initial_raw_text_sha256"] == b["initial_raw_text_sha256"],
                    "same_initial_tokens": a["initial_output_token_ids"] == b["initial_output_token_ids"],
                    "same_selected_text": a["selected_text"] == b["selected_text"],
                    "first_quality": str(qa), "second_quality": str(qb), "quality_delta_first_minus_second": str(qa - qb),
                    "first_output_tokens": ta, "second_output_tokens": tb, "output_tokens_delta_first_minus_second": ta - tb,
                    "first_calls": a["actual_cost"]["call_count"], "second_calls": b["actual_cost"]["call_count"]}
            for key in ("input_token_count", "generation_call_wall_seconds", "cuda_event_span_milliseconds"):
                pair["first_" + key] = a["actual_cost"][key]
                pair["second_" + key] = b["actual_cost"][key]
                pair[key + "_delta_first_minus_second"] = a["actual_cost"][key] - b["actual_cost"][key]
            for rate in rates:
                pair["net_reward_delta_eta_" + str(rate)] = str(qa - qb - rate * (ta - tb))
            pairs.append(pair)
        for group, indices in groups.items():
            a = score["policies"][first]["groups"][group]
            b = score["policies"][second]["groups"][group]
            subset = [r for r in pairs if r["first"] == first and r["second"] == second and r["packet_index"] in indices]
            result = {"first": first, "second": second, "group": group, "packets": len(indices),
                      "identical_selected_texts": sum(r["same_selected_text"] for r in subset),
                      "equal_quality_packets": sum(Fraction(r["quality_delta_first_minus_second"]) == 0 for r in subset),
                      "output_tokens_delta_first_minus_second": sum(r["output_tokens_delta_first_minus_second"] for r in subset),
                      "generation_wall_delta_first_minus_second": a["actual_call_cost_total"]["generation_call_wall_seconds"] - b["actual_call_cost_total"]["generation_call_wall_seconds"],
                      "policy_wall_delta_first_minus_second": a["policy_wall_seconds_including_evidence_writes"] - b["policy_wall_seconds_including_evidence_writes"],
                      "control_wall_delta_first_minus_second": a["control_compute_wall_seconds"] - b["control_compute_wall_seconds"]}
            for rate in rates:
                result["displayed_ce_delta_eta_" + str(rate)] = str(Decimal(a["empirical_net_ce_rho_1"][str(rate)]) - Decimal(b["empirical_net_ce_rho_1"][str(rate)]))
            group_pairs.append(result)
    args.out.mkdir(parents=True)
    for name, records in (("PAIRED_PACKETS.csv", pairs), ("PAIRED_PARTICIPANTS.csv", group_pairs)):
        with (args.out / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    result = {"schema": "hepta.ndu.frozen-online-paired-analysis.v1",
              "score_identity": digest(score_path), "source_identity": digest(Path(__file__)),
              "target_identity": digest(args.targets), "independent_metric_records_checked": metrics_checked,
              "independent_ce_values_checked": ce_checks, "paired_packet_records": len(pairs),
              "paired_group_records": len(group_pairs), "all_checks_passed": True,
              "group_pairs": group_pairs, "new_model_calls": 0, "new_training_calls": 0,
              "post_scoring_descriptive_analysis": True, "selected_new_policy": False,
              "strict_rounding_or_population_claim": False,
              "target_text_exported": False, "runtime_costs_are_original_recordings": True}
    (args.out / "PAIRED_ANALYSIS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: result[k] for k in ("independent_metric_records_checked", "independent_ce_values_checked", "paired_packet_records", "paired_group_records", "all_checks_passed")}, indent=2))


if __name__ == "__main__":
    main()
