"""Freeze raw histories and boundary cases without computing model inputs from beliefs."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from artifact import Q, canonical, load_artifact, sha


def build_cases(weights, original_fixture, output):
    artifact = load_artifact(weights)
    manifest = json.loads(artifact.manifest)
    source = json.loads(Path(original_fixture).read_text())
    profiles = artifact.arrays["action_profiles_q24"]
    def raw_event(a, o, budget):
        return [a * Q, o * Q, *map(int, profiles[a]), budget]
    groups = []
    episodes = []
    for i, episode in enumerate(source["episodes"]):
        episodes.append(dict(name="retained-v2-" + str(i), prior_q24=round(episode["prior"] * Q),
            budget_q24=episode["budget_q24"],
            raw_q24=[r["input_features_q24"] for r in episode["records"]],
            price_profile=[int(r["generation"] == 2) for r in episode["records"]]))
    groups.append(dict(name="retained_raw_v2", episodes=episodes, dense_evaluation=True))
    episodes = []
    for i, prior in enumerate((0., 1. / Q, .013, .27, .5, .81, .99, 1.)):
        for j, budget in enumerate((0, 8 * Q)):
            raw = []
            for t in range(64):
                a = (0, t % 2, (t // 5 + i) % 2, 1)[i % 4]
                o = int((t * t + 3 * t + i + t // 7) % 7 >= 3)
                raw.append(raw_event(a, o, budget))
            episodes.append(dict(name=f"shifted-{i}-{j}", prior_q24=round(prior * Q), budget_q24=budget,
                raw_q24=raw, price_profile=[int(21 <= t < 42) for t in range(64)]))
    groups.append(dict(name="shifted_priors_64_events", episodes=episodes, dense_evaluation=True))
    episodes = []
    for k in range(2):
        policy_costs = sorted(set(map(int, artifact.arrays["policy_cost_units"][k, 3])))
        for a in range(2):
            spent = int(artifact.arrays["action_cost_units"][k, a])
            budgets = {0, 8 * Q}
            for future in policy_costs:
                threshold = Fraction((spent + future) * Q, manifest["cost_denominator"])
                lower = threshold.numerator // threshold.denominator
                for b in (lower - 1, lower, lower + 1):
                    if 0 <= b <= 8 * Q:
                        budgets.add(b)
            for b in sorted(budgets):
                for prior, observation in ((0, 0), (Q, 1)):
                    episodes.append(dict(name=f"boundary-{k}-{a}-{b}-{prior}", prior_q24=prior,
                        budget_q24=b, raw_q24=[raw_event(a, observation, b)], price_profile=[k]))
    for start in range(0, len(episodes), 64):
        groups.append(dict(name="q24_budget_boundary_" + str(start // 64),
            episodes=episodes[start:start + 64], dense_evaluation=False))
    groups.append(dict(name="maximum_int64_ledger", dense_evaluation=False, episodes=[
        dict(name="max-cost-" + str(prior), prior_q24=prior, budget_q24=8 * Q,
            raw_q24=[raw_event(1, t % 2, 8 * Q) for t in range(64)], price_profile=[1] * 64)
        for prior in (0, Q)]))
    groups.append(dict(name="observation_aliasing", dense_evaluation=False, episodes=[
        dict(name="six-hold-history-" + str(bits), prior_q24=Q // 2, budget_q24=8 * Q,
            raw_q24=[raw_event(0, (bits >> (5 - t)) & 1, 8 * Q) for t in range(6)], price_profile=[0] * 6)
        for bits in range(64)]))
    payload = dict(schema="hcsn.projective-raw-cases.v1", model_identity=artifact.identity,
        generator_sha256=sha(__file__), original_fixture_sha256=sha(original_fixture),
        source_feature_vectors_used=False, posterior_is_initial_prior_only=True,
        initial_prior_contract="Each episode prior is rounded once to Q24; later posterior is computed inside the module.",
        fitting_examples=0, forced_observed_histories=True, groups=groups,
        group_count=len(groups), episodes=sum(len(g["episodes"]) for g in groups),
        events=sum(len(e["raw_q24"]) for g in groups for e in g["episodes"]),
        tests=dict(fp64_posterior_atol=2e-14, fp64_features_atol=3e-13,
                   fp64_scan_atol=3e-13, dense_semantic_atol=2e-4,
                   require_dense_quality_gain=False, keep_all_decision_mismatches=True),
        interpretation="Frozen supplied-law tests, not evidence of a broadly trained foundation model.")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as f:
        f.write(canonical(payload) + b"\n")
    print(json.dumps(dict(episodes=payload["episodes"], events=payload["events"], cases_sha256=sha(output))))
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "original-fixture", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    build_cases(args.weights, args.original_fixture, args.output)
