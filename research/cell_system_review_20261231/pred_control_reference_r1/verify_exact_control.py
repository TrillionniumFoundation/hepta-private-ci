"""Independent full-path enumeration for the bounded sensing reference."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import sys

from exact_control import canonical_belief, condition, propagate, solve


def packed(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {key: packed(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [packed(item) for item in value]
    return value


def policies(depth):
    stops = [("commit_minus",), ("commit_plus",), ("abstain",)]
    if depth == 0:
        return stops
    children = policies(depth - 1)
    return stops + [("wait", child) for child in children] + [
        ("observe", left, right) for left in children for right in children]


def full_paths(belief, horizon):
    """Enumerate all latent paths and potential emissions, including hidden ones."""
    paths = []
    for p, h, initial, prior in belief:
        for latent in product((-1, 1), repeat=horizon):
            for observations in product((-1, 1), repeat=horizon):
                mass, previous = prior, initial
                for sign, observed in zip(latent, observations):
                    mass *= (1 - h if sign == previous else h)
                    mass *= (p if observed == sign else 1 - p)
                    previous = sign
                if mass:
                    paths.append((latent[-1] if latent else initial, observations, mass))
    assert sum((path[2] for path in paths), F(0)) == 1
    return paths


def evaluate(policy, paths, sensing_cost, waiting_cost, abstention_reward):
    total = F(0)
    observations_used = F(0)
    waits_used = F(0)
    for terminal, observations, mass in paths:
        node, cursor, cost, sensed, waited = policy, 0, F(0), 0, 0
        while node[0] in ("wait", "observe"):
            if cursor >= len(observations):
                raise AssertionError("policy queried after the fixed deadline")
            if node[0] == "wait":
                cost += waiting_cost
                waited += 1
                node = node[1]
            else:
                cost += sensing_cost
                sensed += 1
                node = node[1 if observations[cursor] == -1 else 2]
            cursor += 1
        if node[0] == "abstain":
            reward = abstention_reward
        elif node[0] in ("commit_minus", "commit_plus"):
            action = -1 if node[0] == "commit_minus" else 1
            reward = F(int(action == terminal))
        else:
            raise AssertionError("a positive-mass path entered an unreachable child")
        total += mass * (reward - cost)
        observations_used += mass * sensed
        waits_used += mass * waited
    return {"value": total, "expected_observations": observations_used,
            "expected_waits": waits_used}


def main(output):
    if output.exists():
        raise FileExistsError("keep original results; choose a new output path")
    checks = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    belief = canonical_belief([(F(3, 4), F(1, 8), -1, F(1, 2)),
                              (F(3, 4), F(1, 8), 1, F(1, 2))])
    cost, wait, abstain = F(1, 20), F(1, 200), F(2, 5)
    paths = full_paths(belief, 2)
    table = []
    for index, policy in enumerate(policies(2)):
        table.append({"id": index, "policy": policy,
                      **evaluate(policy, paths, cost, wait, abstain)})
    answer = solve(belief, 2, cost, wait, abstain)
    check("all_243_depth_two_policies_present", len(table) == 243)
    check("dynamic_value_equals_full_path_policy_maximum",
          answer['value'] == max(row['value'] for row in table))
    selected = evaluate(answer['policy'], paths, cost, wait, abstain)
    check("selected_policy_full_path_value_matches", selected['value'] == answer['value'])
    check("chosen_information_policy_beats_immediate_symmetric_commit", answer['value'] > F(1, 2))
    check("all_policy_observation_counts_respect_depth_two", all(row['expected_observations'] <= 2 for row in table))
    forgotten = canonical_belief([(F(3, 4), F(1, 2), 1, F(1))])
    fixed_target = solve(forgotten, 1, F(1), F(0), F(0))
    check("known_current_state_is_not_confused_with_random_terminal_state",
          fixed_target['value'] == F(1, 2))

    static = canonical_belief([(F(3, 4), F(0), -1, F(1, 2)),
                              (F(3, 4), F(0), 1, F(1, 2))])
    adaptive = solve(static, 3, F(1, 50), F(0), F(0))
    adaptive_paths = evaluate(adaptive['policy'], full_paths(static, 3), F(1, 50), F(0), F(0))
    check("three_step_value_matches_analytic_adaptive_majority", adaptive['value'] == F(637, 800))
    check("selected_adaptive_policy_matches_full_paths", adaptive_paths['value'] == adaptive['value'])
    check("expected_senses_is_19_over_8", adaptive_paths['expected_observations'] == F(19, 8))
    check("adaptive_stopping_beats_always_acquiring_three",
          adaptive['value'] > F(27, 32) - 3 * F(1, 50))
    expensive = solve(static, 3, F(1, 2), F(0), F(0))
    check("excessive_information_cost_commits_without_sensing", expensive['policy'][0] == 'commit_minus')
    abstention = solve(static, 3, F(1, 50), F(0), F(4, 5))
    check("abstention_is_compared_inside_adaptive_policy", abstention['value'] >= F(4, 5))
    endpoint = canonical_belief([(F(1), F(0), 1, F(1))])
    zero, posterior = condition(propagate(endpoint), -1)
    check("impossible_observation_has_zero_mass_and_no_posterior", zero == 0 and posterior is None)
    endpoint_answer = solve(endpoint, 2, F(1, 10), F(0), F(0))
    check("endpoint_zero_branch_is_not_evaluated_as_real_history",
          endpoint_answer['value'] == 1 and endpoint_answer['counts']['zero_evidence_branches'] > 0)
    refusals = 0
    for horizon, sense, waiting, reward in [(True, F(0), F(0), F(0)), (7, F(0), F(0), F(0)),
                                          (2, F(0), F(1), F(0)), (2, F(1), F(0), F(2))]:
        try:
            solve(static, horizon, sense, waiting, reward)
        except (TypeError, ValueError):
            refusals += 1
    check("all_four_contract_violations_rejected", refusals == 4)
    root = Path(__file__).parent
    result = {"schema": "hepta.pred-control.fixed-deadline.exact-reference.r1",
              "scope": "Finite-support passive sensing reference; no Gaussian/HIA/model training or production owner execution.",
              "source_identities": {name: {"bytes": (root / name).stat().st_size,
                  "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()}
                  for name in ('exact_control.py', 'verify_exact_control.py')},
              "checks": checks, "check_count": len(checks), "all_checks_passed": True,
              "exhaustive_depth_two": {"belief": belief, "sensing_cost": cost, "waiting_cost": wait,
                  "abstention_reward": abstain, "positive_mass_full_paths": len(paths),
                  "all_policies": table, "solution": answer},
              "adaptive_three_step": {"solution": adaptive, "path_evaluation": adaptive_paths},
              "expensive_information": expensive, "abstention": abstention,
              "fixed_terminal_target": fixed_target,
              "endpoint": endpoint_answer,
              "new_random_samples_training_native_owner_runs": 0}
    output.write_text(json.dumps(packed(result), indent=2, sort_keys=True) + '\n')
    print(json.dumps({"status": "passed", "checks": len(checks), "policies_enumerated": len(table),
                      "output_bytes": output.stat().st_size,
                      "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
