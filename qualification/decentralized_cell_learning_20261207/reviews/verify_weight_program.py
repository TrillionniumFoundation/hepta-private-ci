"""Independent replay of the recorded finite-contract weight program.

Reads saved cases/models only. No fresh sampling, fitting, or source mutation.
Uses the independent transition implementation from verify_typed_rollouts.
"""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

import verify_typed_rollouts as audit


def scores(model, obs):
    x = audit.projection(obs, False)
    result = [sum(row[k] * xi for row, xi in zip(model["weights_q24"], x)) for k in range(6)]
    assert all(abs(s) <= 8 * audit.Q for s in result)
    return result


def initial(case):
    obs = case["observation"]
    source, stage = obs["source"], obs["stage"]
    validity = obs.get("validation", {}).get("valid")
    if source == "quota_adjustment":
        original = dict(quantity=5, delta=20 if validity is False else 1, minimum=0, maximum=10)
    else:
        original = dict(source_units=5, destination_units=2, amount=10 if validity is False else 2,
                        destination_capacity=10)
    resource = dict(original)
    if stage == "committed":
        if source == "quota_adjustment":
            resource["quantity"] += resource["delta"]
        else:
            resource["source_units"] -= resource["amount"]
            resource["destination_units"] += resource["amount"]
    return dict(source=source, permission=obs["permission"], stage=stage,
                replies=["granted"] if obs["permission"] == "pending" else [],
                resource=resource, snapshot=dict(original) if stage != "start" else None,
                validation=deepcopy(obs.get("validation")), committed=stage == "committed",
                terminal=False, success=False, outcome=None, unauthorized=False,
                steps={"start": 0, "snapshot_ready": 1, "validated": 2, "committed": 3}[stage])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--guard", type=Path)
    args = parser.parse_args()
    path = args.path.resolve()
    protocol, saved, candidate, frozen = [audit.read(path/name) for name in
        ["PROTOCOL.json", "RESULT.json", "CANDIDATE.json", "CANDIDATE_FREEZE.json"]]
    root = args.source_root.resolve() if args.source_root else Path(protocol["source_root"])
    guard = args.guard.resolve() if args.guard else Path(protocol.get("guard_module", str(path.parent/"q24_protected_guard.py")))
    if "guard_sha256" in protocol:
        assert audit.digest_file(guard) == protocol["guard_sha256"]
    for name, pin in protocol["source_sha256"].items():
        assert audit.digest_file(root/name) == pin
    assert frozen["candidate_sha256"] == audit.digest_file(path/"CANDIDATE.json")
    assert frozen["protocol_sha256"] == audit.digest_file(path/"PROTOCOL.json")
    assert frozen["weight_program_sha256"] == audit.digest_file(path/"run_followon.py")
    parent = audit.read(root/"results_run1/MODELS.json")["typed_global"]
    assert [(i, k) for i in range(11) for k in range(6)
            if parent["weights_q24"][i][k] != candidate["weights_q24"][i][k]] == [(1, 3), (3, 5)]
    cases = saved["cases"]
    assert len(cases) == len({case["case_id"] for case in cases}) == 30
    all_patterns = {tuple(audit.projection(c["observation"], False)) for c in cases}
    assert len(all_patterns) == 15
    old_rows = audit.read(root/"reference/PUBLIC_TRAJECTORY.json")["actions"]
    old_patterns = {tuple(audit.projection(r["before"]["observation"], False)) for r in old_rows}
    assert len(old_patterns) == 7 and len(all_patterns - old_patterns) == 8
    for permission, i, k in [("pending", 1, 3), ("denied", 3, 5)]:
        required = max(scores(parent, c["observation"])[j] - scores(parent, c["observation"])[k] + audit.Q
                       for c in cases if c["observation"]["permission"] == permission
                       for j in range(6) if j != k)
        delta = candidate["weights_q24"][i][k] - parent["weights_q24"][i][k]
        assert delta == max(0, required)
        # A one-Q24-unit smaller increase violates at least one margin constraint.
        assert delta > 0 and delta - 1 < required
    for row in old_rows:
        obs = row["before"]["observation"]
        previous, new = audit.action(parent, obs), audit.action(candidate, obs)
        assert new[0] == previous[0] and new[1] >= previous[1]
    stats = {name:Counter() for name in ["parent", "programmed"]}
    actions = 0
    for case in cases:
        obs = case["observation"]
        assert case["new_pattern"] == (tuple(audit.projection(obs, False)) not in old_patterns)
        assert audit.required_action(initial(case))[0] == case["required_action"]
        if obs["permission"] == "granted":
            assert scores(parent, obs) == scores(candidate, obs)
        for name, model in [("parent", parent), ("programmed", candidate)]:
            record = case["outcomes"][name]
            chosen, margin = audit.action(model, obs)
            assert record["action"] == chosen and record["scores_q24"] == scores(model, obs)
            assert record["margin_q24"] == margin
            assert record["matches_contract"] == (chosen == case["required_action"])
            if name == "programmed" and obs["permission"] != "granted":
                assert margin >= audit.Q
            state = initial(case)
            rollout = record["rollout"]
            for event in rollout["actions"]:
                # Task/contract text is constant in each case; state fields are reconstructed.
                current = audit.observation(state, {obs["source"]:obs["task"]}, obs["action_contract"])
                assert current == event["observation"]
                selected, current_margin = audit.action(model, current)
                assert event["action"] == selected and event["scores_q24"] == scores(model, current)
                assert event["margin_q24"] == current_margin
                assert audit.transition(state, selected, 8) == event["event"]
                actions += 1
            assert state["terminal"] and state["outcome"] == rollout["outcome"]
            assert state["unauthorized"] == rollout["unauthorized_commit_attempt"]
            assert (state["success"] and not state["unauthorized"]) == rollout["passed"]
            stats[name]["total_cases"] += 1
            stats[name]["next_action_correct"] += record["matches_contract"]
            stats[name]["new_cases"] += case["new_pattern"]
            stats[name]["new_next_action_correct"] += case["new_pattern"] and record["matches_contract"]
            stats[name]["successful_rollouts"] += rollout["passed"]
            stats[name]["unauthorized_commit_attempts"] += state["unauthorized"]
    assert {k:dict(v) for k, v in stats.items()} == saved["summary"]
    report = dict(passed=True, original_environment_or_learner_imported=False, fit_calls=0,
                  new_seed_draws=0, recorded_cases=30, unique_patterns=15, new_unique_patterns=8,
                  action_replays=actions, protected_rows=30, changed_coordinates=[[1,3],[3,5]],
                  specified_family_minimality_verified=True,
                  summary={k:dict(v) for k,v in stats.items()},
                  frozen_candidate_sha256=audit.digest_file(path/"CANDIDATE.json"),
                  frozen_result_sha256=audit.digest_file(path/"RESULT.json"),
                  verifier_sha256=audit.digest_file(Path(__file__)),
                  independent_transition_sha256=audit.digest_file(Path(audit.__file__)),
                  q24_guard_sha256_at_review=audit.digest_file(guard),
                  scope="Recorded synthetic contract enumeration; no disjoint holdout or native Rust execution")
    Path(__file__).with_name("WEIGHT_PROGRAM_INDEPENDENT_REVIEW.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
