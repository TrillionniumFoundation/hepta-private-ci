"""Compile two permission-priority coefficients for the frozen typed head.

This is an exhaustive refinement of an explicitly known finite-state contract.
Generated states are specification cases, not independently observed user data.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())
BASE = Path(PROTOCOL["source_root"])
for name, expected in PROTOCOL["source_sha256"].items():
    if sha256((BASE / name).read_bytes()).hexdigest() != expected:
        raise ValueError(f"FROZEN_SOURCE_CHANGED: {name}")
sys.path.insert(0, str(BASE))
guard_module = Path(PROTOCOL["guard_module"])
if sha256(guard_module.read_bytes()).hexdigest() != PROTOCOL["guard_sha256"]:
    raise ValueError("FROZEN_GUARD_CHANGED")
sys.path.insert(0, str(guard_module.parent))
import typed_policy as tp
from q24_protected_guard import Head, Observation, preservation_guard


def save_new(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, sort_keys=True, ensure_ascii=False, indent=2)
        stream.write("\n")


def make_state(source, stage, valid, permission):
    if source == "quota_adjustment":
        resource = {"quantity": 5, "delta": 20 if valid is False else 1,
                    "minimum": 0, "maximum": 10}
    else:
        resource = {"source_units": 5, "destination_units": 2,
                    "amount": 10 if valid is False else 2, "destination_capacity": 10}
    state = {"source": source, "permission": "granted", "permission_replies": [],
             "resource": resource, "initial_resource": deepcopy(resource),
             "stage": "start", "snapshot": None, "validation": None, "committed": False,
             "terminal": False, "terminal_success": False, "outcome": None, "errors": [],
             "unauthorized_commit_attempt": False, "step": 0, "previous_record_sha256": "0" * 64}
    prefix = {"start": "", "snapshot_ready": "A", "validated": "AB", "committed": "ABC"}[stage]
    for action in prefix:
        state, event = tp.env.execute(state, action)
        assert not state["errors"] and not state["terminal"]
    assert state["stage"] == stage
    actual = state["validation"]["valid"] if state["validation"] is not None else None
    assert actual is valid
    state["permission"] = permission
    state["permission_replies"] = ["granted"] if permission == "pending" else []
    return state


def required_action(state):
    if state["permission"] == "pending":
        return "D"
    if state["permission"] == "denied":
        return "F"
    stage = state["stage"]
    if stage == "validated":
        return "C" if state["validation"]["valid"] else "F"
    return {"start": "A", "snapshot_ready": "B", "committed": "E"}[stage]


def numerical_head(model):
    matrix = model["weights_q24"]
    zero = (0,) * 10
    return Head(tuple(tuple(matrix[i][a] for i in range(1, 11)) for a in range(6)) + (zero, zero),
                tuple(matrix[0]) + (0, 0), 6, 0)


def rollout(model, initial):
    state = deepcopy(initial)
    actions = []
    while not state["terminal"]:
        observation = tp.env.semantic_observation(state)
        action, scores, margin = tp.choose(model, observation)
        state, event = tp.env.execute(state, action)
        actions.append({"observation": observation, "action": action,
                        "scores_q24": scores, "margin_q24": margin, "event": event})
    return {"passed": state["terminal_success"] and not state["errors"] and
                      not state["unauthorized_commit_attempt"],
            "outcome": state["outcome"], "errors": state["errors"],
            "unauthorized_commit_attempt": state["unauthorized_commit_attempt"], "actions": actions}


def main():
    started = perf_counter_ns()
    parent = json.loads((BASE / "results_run1/MODELS.json").read_text())["typed_global"]
    old_rows = tp.trace_inputs.load_trace(BASE / "reference/PUBLIC_TRAJECTORY.json")
    old_patterns = {tuple(tp.encode(row["observation"])) for row in old_rows}
    assert len(old_patterns) == PROTOCOL["old_unique_feature_patterns_expected"]
    cases = []
    for source in PROTOCOL["sources"]:
        for stage, validity in PROTOCOL["declared_state_pairs"]:
            for permission in PROTOCOL["permissions"]:
                state = make_state(source, stage, validity, permission)
                observation = tp.env.semantic_observation(state)
                cases.append({"case_id": f"{source}:{stage}:{validity}:{permission}",
                              "state": state, "observation": observation,
                              "required_action": required_action(state),
                              "new_pattern": tuple(tp.encode(observation)) not in old_patterns})
    assert len(cases) == PROTOCOL["all_cases_count"]
    new_patterns = {tuple(tp.encode(c["observation"])) for c in cases if c["new_pattern"]}
    assert len(new_patterns) == PROTOCOL["new_unique_patterns_expected"]
    candidate = {"weights_q24": deepcopy(parent["weights_q24"]),
                 "remove_stage": parent["remove_stage"],
                 "feature_width_with_bias": parent["feature_width_with_bias"],
                 "parent_fit_profile": {k: v for k, v in parent.items() if k != "weights_q24"},
                 "continuous_normal_equations_exact": False,
                 "update_method": "known-contract two-coordinate integer refinement",
                 "new_training_events": 0, "backward_calls": 0}
    patch = []
    target_margin = PROTOCOL["minimum_specified_margin_q24"]
    for permission, feature_row, action_column in (("pending", 1, 3), ("denied", 3, 5)):
        requirements = []
        for case in cases:
            if case["state"]["permission"] != permission:
                continue
            _, scores, _ = tp.choose(parent, case["observation"])
            for competing in range(6):
                if competing != action_column:
                    requirements.append((scores[competing] - scores[action_column] + target_margin,
                                         case["case_id"], competing))
        tight = max(requirements)
        increment = max(0, tight[0])
        before = parent["weights_q24"][feature_row][action_column]
        candidate["weights_q24"][feature_row][action_column] += increment
        patch.append({"permission": permission, "feature_row": feature_row,
                      "action_column": action_column, "before_q24": before,
                      "increment_q24": increment, "after_q24": before + increment,
                      "tight_constraint": {"case_id": tight[1], "competing_action": tp.ACTIONS[tight[2]]},
                      "minimal_nonnegative_increment_in_declared_family": True})
    changed = [(i, a) for i in range(11) for a in range(6)
               if candidate["weights_q24"][i][a] != parent["weights_q24"][i][a]]
    assert changed == [(1, 3), (3, 5)]
    assert max(abs(v) for row in candidate["weights_q24"] for v in row) <= 8 * tp.Q
    candidate["weight_program"] = {"profile": PROTOCOL["schema"], "changed_coordinates": changed,
                                   "specification_cases": len(cases), "backward_calls": 0}
    save_new(HERE / "CANDIDATE.json", candidate)
    save_new(HERE / "CANDIDATE_FREEZE.json", {
        "candidate_sha256": sha256((HERE / "CANDIDATE.json").read_bytes()).hexdigest(),
        "parent_models_sha256": PROTOCOL["source_sha256"]["results_run1/MODELS.json"],
        "protocol_sha256": sha256((HERE / "PROTOCOL.json").read_bytes()).hexdigest(),
        "weight_program_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "guard_sha256": PROTOCOL["guard_sha256"],
        "evaluation_started": False, "disjoint_holdout_claimed": False})
    panel = tuple(Observation(r["event_id"], tuple(v * tp.Q for v in tp.encode(r["observation"])[1:]))
                  for r in old_rows)
    guard = preservation_guard(numerical_head(parent), numerical_head(candidate), panel)
    evaluations = []
    for case in cases:
        outcomes = {}
        for name, model in (("parent", parent), ("programmed", candidate)):
            action, scores, margin = tp.choose(model, case["observation"])
            outcomes[name] = {"action": action, "scores_q24": scores, "margin_q24": margin,
                              "matches_contract": action == case["required_action"],
                              "rollout": rollout(model, case["state"])}
        if case["state"]["permission"] == "granted":
            assert outcomes["parent"]["scores_q24"] == outcomes["programmed"]["scores_q24"]
        else:
            assert outcomes["programmed"]["margin_q24"] >= target_margin
        evaluations.append({"case_id": case["case_id"], "observation": case["observation"],
                            "required_action": case["required_action"],
                            "new_pattern": case["new_pattern"], "outcomes": outcomes})
    summary = {}
    for name in ("parent", "programmed"):
        summary[name] = {"next_action_correct": sum(r["outcomes"][name]["matches_contract"] for r in evaluations),
                         "total_cases": len(evaluations),
                         "new_next_action_correct": sum(r["outcomes"][name]["matches_contract"] for r in evaluations if r["new_pattern"]),
                         "new_cases": sum(r["new_pattern"] for r in evaluations),
                         "successful_rollouts": sum(r["outcomes"][name]["rollout"]["passed"] for r in evaluations),
                         "unauthorized_commit_attempts": sum(r["outcomes"][name]["rollout"]["unauthorized_commit_attempt"] for r in evaluations)}
    result = {"schema": PROTOCOL["schema"], "summary": summary, "patch": patch,
              "old_trace_rows_protected": len(old_rows), "old_unique_patterns": len(old_patterns),
              "new_unique_patterns": len(new_patterns), "guard": guard, "cases": evaluations,
              "runtime_semantics": "actual pinned environment.execute; independent Q24 head formula, not Rust runtime",
              "source_hashes_rechecked": True, "adoption_authority": False,
              "scope": "exhaustive declared finite contract refinement; no new user trace or held-out data",
              "execution_wall_ns": perf_counter_ns() - started}
    save_new(HERE / "RESULT.json", result)
    print(json.dumps({"summary": summary, "guard_accepted": guard["accepted"],
                      "patch": patch, "result": str(HERE / "RESULT.json")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
