"""Four equal-participant descriptive summaries; no label or fitting interface."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

from freeze_decisions import HERE, need, read, sha, write

PLAN_SHA256 = "a8d2baec74bb85c4b4d96f8d143b8f7f0c1dff6069b565630029b9a647c05e13"


def average(values):
    return str(sum(F(str(value)) for value in values) / len(values))


def ce_average(values):
    with localcontext() as context:
        context.prec = 80
        return format(sum(Decimal(value) for value in values) / len(values), ".18g")


def summarize(scores, plan):
    participants = plan["participants"]
    need(sorted(scores["participants"]) == participants, "frozen four participants")
    primary = plan["primary_by_score_schema"][scores["schema"]]
    need(primary in scores["policies"], "fixed primary policy present")
    need(len(scores["policies"]) == plan["policy_counts_by_score_schema"][scores["schema"]], "complete declared policy menu")
    policies, paired = {}, {}
    for policy, result in scores["policies"].items():
        groups = result["groups"]
        need(set(groups) == {"all_sealed_test", *participants} and groups["all_sealed_test"]["packets"] == 32
             and all(groups[p]["packets"] == 8 for p in participants), "fixed cohort and cluster quotas")
        cost_key = "actual_call_cost_total" if "actual_call_cost_total" in groups[participants[0]] else "trace_cost_total"
        quality_keys = set(groups[participants[0]]["mean_quality"])
        cost_keys = set(groups[participants[0]][cost_key])
        rates = set(groups[participants[0]]["empirical_net_ce_rho_1"])
        need(rates == {"0", "1/256", "1/64"}, "all predeclared token rates")
        auxiliary = [key for key in ("control_compute_wall_seconds", "policy_wall_seconds_including_evidence_writes") if key in groups[participants[0]]]
        need(all(set(groups[p]["mean_quality"]) == quality_keys and set(groups[p][cost_key]) == cost_keys
                 and set(groups[p]["empirical_net_ce_rho_1"]) == rates for p in participants), "matching cluster metric fields")
        policies[policy] = {"cost_provenance": cost_key, "participant_aggregates": {p: groups[p] for p in participants},
            "equal_participant_mean_quality": {key: average([groups[p]["mean_quality"][key] for p in participants]) for key in sorted(quality_keys)},
            "equal_participant_exact_caption_rate": str(sum(F(groups[p]["exact_captions"], 8) for p in participants)/4),
            "mean_participant_cost_total": {key: average([groups[p][cost_key][key] for p in participants]) for key in sorted(cost_keys)},
            "mean_of_participant_per_caption_cost": {key: str(sum(F(str(groups[p][cost_key][key]))/8 for p in participants)/4) for key in sorted(cost_keys)},
            "mean_participant_auxiliary_time": {key: average([groups[p][key] for p in participants]) for key in auxiliary},
            "arithmetic_mean_participant_ce": {rate: ce_average([groups[p]["empirical_net_ce_rho_1"][rate] for p in participants]) for rate in sorted(rates)},
            "pooled_global_ce_retained_separately": groups["all_sealed_test"]["empirical_net_ce_rho_1"]}
    base = policies[primary]
    for other, result in policies.items():
        if other == primary:
            continue
        need(result["cost_provenance"] == base["cost_provenance"], "paired cost provenance")
        differences = {}
        for participant in participants:
            first, second = base["participant_aggregates"][participant], result["participant_aggregates"][participant]
            key = result["cost_provenance"]
            with localcontext() as context:
                context.prec = 80
                differences[participant] = {
                    "mean_quality": {metric: str(F(first["mean_quality"][metric])-F(second["mean_quality"][metric])) for metric in first["mean_quality"]},
                    "exact_caption_rate": str(F(first["exact_captions"]-second["exact_captions"], 8)),
                    "cost_total": {metric: str(F(str(first[key][metric]))-F(str(second[key][metric]))) for metric in first[key]},
                    "auxiliary_time": {metric: str(F(str(first[metric]))-F(str(second[metric]))) for metric in base["mean_participant_auxiliary_time"]},
                    "empirical_ce_difference": {rate: format(Decimal(first["empirical_net_ce_rho_1"][rate])-Decimal(second["empirical_net_ce_rho_1"][rate]), ".18g") for rate in first["empirical_net_ce_rho_1"]}}
        paired[other] = {"direction": "fixed primary minus comparator", "participant_differences": differences,
            "equal_participant_mean_quality_difference": {metric: average([differences[p]["mean_quality"][metric] for p in participants]) for metric in differences[participants[0]]["mean_quality"]},
            "equal_participant_mean_cost_total_difference": {metric: average([differences[p]["cost_total"][metric] for p in participants]) for metric in differences[participants[0]]["cost_total"]},
            "equal_participant_mean_auxiliary_time_difference": {metric: average([differences[p]["auxiliary_time"][metric] for p in participants]) for metric in differences[participants[0]]["auxiliary_time"]},
            "equal_participant_mean_ce_difference": {rate: ce_average([differences[p]["empirical_ce_difference"][rate] for p in participants]) for rate in differences[participants[0]]["empirical_ce_difference"]}}
    return {"schema": "hepta.ndu.fixed-cohort-cluster-summary.v1", "primary": primary, "participants": participants,
            "cluster_weight": "1/4", "policies": policies, "fixed_primary_paired_comparisons": paired,
            "all_policies_and_rates_retained": True, "target_file_read_by_summary": False,
            "source_contains_derived_test_scores": True, "thirty_two_independent_population_units_claimed": False,
            "population_confidence_bounds": False, "bootstrap_or_significance_testing": False, "fixed_cohort_description_only": True,
            "mean_participant_ce_is_not_pooled_global_ce": True,
            "ce_summary_uses_previously_displayed_18_digit_participant_values": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    need(not args.out.exists(), "refuse cluster summary overwrite")
    scores, scores_id = read(args.scores)
    plan, plan_id = read(HERE / "CLUSTER_REPORTING_PLAN.json")
    need(plan_id["sha256"] == PLAN_SHA256, "frozen cluster reporting plan")
    result = summarize(scores, plan)
    result["input_artifacts"] = {"scores": scores_id, "reporting_plan": plan_id}
    result["source_sha256"] = sha(Path(__file__).read_bytes())
    write(args.out, result)


if __name__ == "__main__":
    main()
