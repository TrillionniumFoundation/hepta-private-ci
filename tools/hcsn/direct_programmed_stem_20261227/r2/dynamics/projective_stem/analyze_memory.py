"""Belief-reset ablation on qualified GPU outputs; the exact cost ledger is preserved."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from artifact import Q, canonical, load_artifact, sha
from reference import observation_aliasing_bound, root_values, scalar_step


def analyze(weights, cases, compact, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    artifact = load_artifact(weights)
    data = json.loads(Path(cases).read_text())
    compact = Path(compact)
    qualification = json.loads((compact / "QUALIFICATION.json").read_text())
    if (qualification["passed"] is not True or qualification["model_identity"] != artifact.identity
            or qualification["protocol"]["cases_sha256"] != sha(cases)
            or qualification["forward_arrays_sha256"] != sha(compact / "FORWARD_ARRAYS.npz")):
        raise ValueError("analysis requires the exact qualified raw-history run")
    costs = tuple(tuple(Fraction.from_float(float(x)) for x in row) for row in artifact.arrays["action_cost"])
    groups, retained = [], {}
    with np.load(compact / "FORWARD_ARRAYS.npz", allow_pickle=False) as arrays:
        for k, group in enumerate(data["groups"]):
            actual, actions = arrays[f"g{k}_posterior"], arrays[f"g{k}_selected_action"]
            reset, selected = np.zeros_like(actual), np.zeros_like(actions)
            regret, exact_regret = np.zeros_like(actual), np.zeros_like(actual)
            for i, episode in enumerate(group["episodes"]):
                initial = episode["prior_q24"] / Q
                spent, budget = Fraction(0), Fraction(episode["budget_q24"], Q)
                for t, (raw, profile) in enumerate(zip(episode["raw_q24"], episode["price_profile"])):
                    a, o = raw[0] // Q, raw[1] // Q
                    spent += costs[profile][a]
                    reset[i, t], _ = scalar_step(initial, a, o)
                    remaining, depth = budget - spent, min(3, 63 - t)
                    scores = root_values(float(reset[i, t]), costs[profile], remaining, depth)
                    quantized = [0] + [(-2 * Q if v is None else round(v / 4 * Q)) for v in scores[1:]]
                    selected[i, t] = max(range(3), key=lambda j: quantized[j])
                    truth = root_values(float(actual[i, t]), costs[profile], remaining, depth)
                    if remaining >= 0:
                        best = max(v for v in truth if v is not None)
                        regret[i, t] = max(0., best - truth[int(selected[i, t])])
                        exact_regret[i, t] = max(0., best - truth[int(actions[i, t])])
            result = dict(name=group["name"], events=int(actual.size),
                posterior_conditional_brier_excess_mean=float(np.mean((reset - actual) ** 2)),
                posterior_max_absolute_difference=float(np.max(np.abs(reset - actual))),
                reset_vs_stateful_changed_actions=int(np.count_nonzero(selected != actions)),
                reset_policy_conditional_regret_mean=float(regret.mean()),
                reset_policy_conditional_regret_max=float(regret.max()),
                stateful_q24_conditional_regret_mean=float(exact_regret.mean()))
            if group["name"] == "observation_aliasing":
                witnesses = []
                for o in (0, 1):
                    ids = [i for i, e in enumerate(group["episodes"]) if e["raw_q24"][-1][1] == o * Q]
                    low, high = min(ids, key=lambda i: actual[i, -1]), max(ids, key=lambda i: actual[i, -1])
                    pair = next(((i, j) for i in ids for j in ids if actions[i, -1] != actions[j, -1]), None)
                    witnesses.append(dict(last_observation=o,
                        identical_latest_raw=group["episodes"][low]["raw_q24"][-1] == group["episodes"][high]["raw_q24"][-1],
                        minimum_history_index=low, maximum_history_index=high,
                        minimum_gpu_posterior=float(actual[low, -1]), maximum_gpu_posterior=float(actual[high, -1]),
                        different_decision_pair=None if pair is None else list(pair),
                        decision_pair_posteriors=[] if pair is None else [float(actual[i, -1]) for i in pair],
                        decision_pair_actions=[] if pair is None else [int(actions[i, -1]) for i in pair]))
                result["actual_gpu_same_latest_event_witnesses"] = witnesses
            groups.append(result)
            retained.update({f"g{k}_" + name: value for name, value in dict(reset_posterior=reset,
                reset_action=selected, reset_regret=regret, stateful_q24_regret=exact_regret).items()})
    total = sum(g["events"] for g in groups)
    means = [k for k in groups[0] if k.endswith("_mean")]
    totals = {k: sum(g[k] * g["events"] for g in groups) / total for k in means}
    totals.update(events=total, reset_vs_stateful_changed_actions=sum(g["reset_vs_stateful_changed_actions"] for g in groups))
    report = dict(schema="hcsn.projective-memory-ablation.v1", model_identity=artifact.identity,
        cases_sha256=sha(cases), compact_qualification_sha256=sha(compact / "QUALIFICATION.json"),
        compact_arrays_sha256=sha(compact / "FORWARD_ARRAYS.npz"), analysis_source_sha256=sha(__file__),
        baseline="Reset only physical belief to the initial episode prior before every observation; preserve the actual rational ledger, price profile, horizon and stop rule.",
        score_scope="Conditional analytic losses on forced observed histories, not sampled real-world returns or a closed-loop environment benchmark.",
        exact_stateful_baseline="Independent scalar Bayes and rational Bellman matched the qualified GPU module.",
        groups=groups, totals=totals, optimal_latest_observation_lower_bound=observation_aliasing_bound(costs[0]),
        dense_quality_gain_claim=False, training_examples=0, optimizer_steps=0)
    with (output / "ABLATION_ARRAYS.npz").open("xb") as stream:
        np.savez_compressed(stream, **retained)
    report["arrays_sha256"] = sha(output / "ABLATION_ARRAYS.npz")
    (output / "MEMORY_ABLATION.json").write_bytes(canonical(report) + b"\n")
    print(json.dumps(dict(totals=totals, witnesses=groups[-1]["actual_gpu_same_latest_event_witnesses"])))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "cases", "compact", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    analyze(args.weights, args.cases, args.compact, args.output)
