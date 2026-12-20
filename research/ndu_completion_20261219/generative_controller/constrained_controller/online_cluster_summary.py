"""Raw online reporting addendum; consumes derived scores, never target files."""
from fractions import Fraction as F

from cluster_summary import average, summarize as summarize_clusters
from freeze_decisions import HERE, need, read, sha

PLAN_SHA256 = "e2f6958f610338550d63d6acda261a6e4993df5b9e88dcdb5fa43b5f7cacd67a"


def read_reporting_plan():
    plan, identity = read(HERE / "constrained_controller/ONLINE_REPORTING_PLAN.json")
    need(identity["sha256"] == PLAN_SHA256, "predeclared raw online reporting identity")
    need(sha((HERE / "cluster_summary.py").read_bytes()) == plan["reused_pure_cluster_summary_source_sha256"],
         "unchanged shared cluster arithmetic")
    return plan, identity


def summarize(scores, plan):
    need(scores["schema"] == plan["score_schema"] and set(scores["policies"]) == set(plan["policies"])
         and scores["rates"] == plan["rates"], "complete predeclared raw online score menu")
    participants = plan["participants"]
    adapter = {"participants": participants, "primary_by_score_schema": {scores["schema"]: plan["primary"]},
               "policy_counts_by_score_schema": {scores["schema"]: 3}}
    result = summarize_clusters(scores, adapter)
    result["schema"] = "hepta.ndu.raw-online-four-cluster-summary.v1"
    time_fields = plan["auxiliary_time_fields"]
    diagnostics = plan["nested_call_diagnostics"]
    primary_groups = scores["policies"][plan["primary"]]["groups"]
    for policy, summary in result["policies"].items():
        groups = scores["policies"][policy]["groups"]
        need(all(set(groups[p]["actual_call_diagnostics"]) == set(diagnostics) for p in participants),
             "complete per-participant nested observations")
        summary["mean_participant_auxiliary_time"] = {key: average([groups[p][key] for p in participants])
                                                      for key in time_fields}
        summary["mean_participant_call_diagnostics"] = {key: average([groups[p]["actual_call_diagnostics"][key]
                                                        for p in participants]) for key in diagnostics}
        if policy == plan["primary"]:
            continue
        paired = result["fixed_primary_paired_comparisons"][policy]
        for person in participants:
            difference = paired["participant_differences"][person]
            difference["auxiliary_time"] = {key: str(F(str(primary_groups[person][key])) - F(str(groups[person][key])))
                                            for key in time_fields}
            difference["call_diagnostics"] = {key: str(F(str(primary_groups[person]["actual_call_diagnostics"][key]))
                                                   - F(str(groups[person]["actual_call_diagnostics"][key]))) for key in diagnostics}
        for output, member, fields in (("equal_participant_mean_auxiliary_time_difference", "auxiliary_time", time_fields),
                                       ("equal_participant_mean_call_diagnostic_difference", "call_diagnostics", diagnostics)):
            paired[output] = {key: average([paired["participant_differences"][p][member][key] for p in participants])
                              for key in fields}
    result["policy_elapsed_definition"] = plan["policy_elapsed_definition"]
    result["nested_cost_diagnostics_are_not_additive_total_wall"] = True
    result["reporting_plan_sha256"] = PLAN_SHA256
    return result
