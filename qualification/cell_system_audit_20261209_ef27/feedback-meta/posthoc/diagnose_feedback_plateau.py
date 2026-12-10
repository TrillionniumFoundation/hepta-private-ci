"""Post-result, read-only algebra on archived feedback originals; no owners or source imports.

This is a diagnostic, not a new preregistration, campaign, or altered pass gate.
"""

import argparse
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path


def exact(value):
    return Fraction(value["numerator"], value["denominator"])


def trace_summary(record):
    return {
        "objective_record": record["id"],
        "theta": record["theta"],
        "objective": str(exact(record["objective"])),
        "per_world_utility": [str(exact(t["value"])) for t in record["traces"]],
        "per_world_probes": [sum(a["operation"] == "probe" for a in t["trace"]) for t in record["traces"]],
        "per_world_actions": [[(a["operation"], a["alias"], a["observed_operation"]) for a in t["trace"]] for t in record["traces"]],
    }


def root_terms(family):
    permutations = list(itertools.permutations(range(5)))
    masses, goal = family["prior_masses"], family["goal"]
    total = sum(masses)
    target = [sum(m for p, m in zip(permutations, masses) if p[a] == goal) for a in range(5)]
    gains = []
    for alias in range(5):
        branches = []
        for observed in range(5):
            indices = [i for i, p in enumerate(permutations) if p[alias] == observed]
            mass = sum(masses[i] for i in indices)
            counts = [sum(masses[i] for i in indices if permutations[i][a] == goal) for a in range(5)]
            branches.append((mass, counts))
        success_gain = Fraction(sum(max(c) for _, c in branches) - max(target), total)
        purity_gain = sum((Fraction(sum(v * v for v in c), total * m) for m, c in branches), Fraction(0))
        purity_gain -= Fraction(sum(v * v for v in target), total * total)
        gains.append((success_gain, purity_gain))
    return Fraction(max(target), total), gains


def initial_decision(family, theta, stop_value, gains):
    beta = (Fraction(1, 2), Fraction(1), Fraction(2), Fraction(4))[theta[0]]
    mixture = (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(1))[theta[1]]
    cap = (0, 1, 2, 4)[theta[2]]
    costs = [Fraction(c, family["cost_denominator"]) for c in family["query_cost_units"]]
    scores = [(1 - mixture) * gain + mixture * purity - beta * cost for (gain, purity), cost in zip(gains, costs)]
    alias = max(range(5), key=scores.__getitem__)  # first maximum, as registered
    stopping = cap == 0 or scores[alias] <= 0
    result = {
        "theta": list(theta), "query_cap": cap,
        "root_probe_scores": [str(x) for x in scores],
        "maximum_root_probe_score": str(scores[alias]),
        "root_decision": "answer" if stopping else "probe",
        "root_probe_alias_if_any": None if stopping else alias,
        "reason": "query_cap_zero" if cap == 0 else "no_positive_probe_score" if stopping else "positive_probe_score",
    }
    if stopping or cap == 1:
        value = stop_value if stopping else stop_value + gains[alias][0] - costs[alias]
        result["exact_expected_utility_for_this_cap_at_most_one_policy"] = str(value)
        result["expected_utility_minus_zero_query"] = str(value - stop_value)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    read = lambda n: json.loads((root / n).read_bytes())
    development, objectives = read("DEVELOPMENT-ORIGINALS.json"), read("OBJECTIVES.json")
    generations, searches = read("FROZEN-GENERATIONS.json"), read("SOURCE-SEARCHES.json")
    rows = []
    for stage, block in enumerate(development):
        for entry in block:
            family = entry["family"]
            key = family["id"]
            val = [x for x in objectives if x["tag"] == f"{stage}:{key}:meta-validation"]
            thetas = sorted({tuple(x["theta"]) for x in val})
            summaries = [trace_summary(x) for x in val]
            signatures = {json.dumps(x["per_world_actions"]) for x in summaries}
            stop, gains = root_terms(family)
            selected = [initial_decision(family, t, stop, gains) for t in thetas]
            inner = [x for x in searches if x["tag"].startswith(f"{stage}:{key}:operator-")]
            rows.append({
                "stage": stage, "family": key, "goal": family["goal"],
                "root_MAP_success": str(stop), "query_cost_units": family["query_cost_units"],
                "selected_policy_root_proofs": selected,
                "common_initial_policy_root_proof": initial_decision(family, (1, 1, 1), stop, gains),
                "number_of_distinct_selected_theta": len(thetas),
                "number_of_distinct_saved_validation_action_traces": len(signatures),
                "selected_policy_global_equivalence_certified": all(s["root_decision"] == "answer" for s in selected) or len(thetas) == 1,
                "validation_records": summaries,
                "inner_selections": [{
                    "operator": x["operator"], "selected": x["selected"],
                    "initial_objective": str(exact(x["calls"][0]["objective"])),
                    "selected_objective": str(exact(x["quality"])),
                } for x in inner],
            })
    stages = []
    for stage, actual in enumerate(generations["actual_self_use"]):
        values = [exact(x["objective"]) for x in actual["evaluations"]]
        inner = [x for x in objectives if x["tag"].startswith(f"{stage}:") and x["tag"].endswith(":inner")]
        family_values = [exact(next(x for x in objectives if x["tag"] == f"{stage}:{e['family']['id']}:meta-validation")["objective"]) for e in development[stage]]
        stages.append({
            "stage": stage, "outer_objectives": [str(v) for v in values],
            "distinct_outer_objective_values": len(set(values)),
            "recomputed_mean_of_family_validation_objectives": str(sum(family_values, Fraction(0)) / len(family_values)),
            "inner_objective_records": len(inner),
            "distinct_inner_theta": len({tuple(x["theta"]) for x in inner}),
            "distinct_inner_objective_values": len({exact(x["objective"]) for x in inner}),
            "inner_recorded_worlds_with_probe": sum(any(a["operation"] == "probe" for a in t["trace"]) for x in inner for t in x["traces"]),
            "parent": actual["parent"], "child": actual["child"],
        })
    report = {
        "schema": "hepta.feedback-posthoc-plateau-algebra.v1", "posthoc_diagnostic_only": True,
        "source_imports": 0, "model_fits": 0, "native_owner_calls": 0, "new_source_search_calls": 0,
        "new_tasks_or_confirmations": 0, "original_artifact_mutations": 0,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_sha256": {n: hashlib.sha256((root / n).read_bytes()).hexdigest() for n in ("DEVELOPMENT-ORIGINALS.json", "OBJECTIVES.json", "FROZEN-GENERATIONS.json", "SOURCE-SEARCHES.json")},
        "family_diagnostics": rows, "stage_diagnostics": stages,
        "all_selected_policies_equivalent_within_each_family": all(r["selected_policy_global_equivalence_certified"] for r in rows),
        "scope": "Root posterior algebra and saved records only. No new policy optimization or confirmation-set use; outcomes cannot be relabelled as a prospective result.",
    }
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
