"""Independent historical replay; never imports the learner/environment or fits."""

import ast
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

Q = 1 << 24


def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def projection(obs, no_stage):
    perm = [int(obs["permission"] == x) for x in ["pending", "granted", "denied"]]
    stages = [int(not no_stage and obs["stage"] == x)
              for x in ["start", "snapshot_ready", "validated", "committed"]]
    valid = obs.get("validation", {}).get("valid")
    return [1] + perm + stages + [int(valid is x) for x in [None, False, True]]


def action(model, obs):
    x = projection(obs, model["remove_stage"])
    scores = [sum(w[k] * xi for w, xi in zip(model["weights_q24"], x)) for k in range(6)]
    best = sorted(range(6), key=lambda k: (-scores[k], k))[0]
    margin = min(scores[best] - scores[k] for k in range(6) if k != best)
    return "ABCDEF"[best], margin


def historical_initials(seed, tasks):
    # Reconstruct the same committed seed; there is no fresh random draw or fit.
    rng = random.Random(int(seed, 16))
    rows = []
    for source in sorted(tasks):
        for plan in ["granted_valid", "pending_delay_grant", "pending_deny", "granted_invalid"]:
            valid = plan != "granted_invalid"
            if source == "quota_adjustment":
                lower = rng.randint(0, 20)
                upper = lower + rng.randint(50, 200)
                quantity = rng.randint(lower, upper)
                target = rng.randint(lower, upper) if valid else upper + rng.randint(1, 50)
                resource = dict(quantity=quantity, delta=target - quantity, minimum=lower, maximum=upper)
            else:
                cap = rng.randint(50, 200)
                dst = rng.randint(0, cap - 1)
                src = rng.randint(1, 200)
                amount = rng.randint(1, min(src, cap - dst)) if valid else src + rng.randint(1, 50)
                resource = dict(source_units=src, destination_units=dst, amount=amount, destination_capacity=cap)
            ref = format(rng.getrandbits(128), "032x")
            replies = ["pending", "granted"] if plan == "pending_delay_grant" else ["denied"]
            state = dict(source=source, permission="pending" if plan.startswith("pending") else "granted",
                         stage="start", replies=replies, resource=resource, snapshot=None,
                         validation=None, committed=False, terminal=False, success=False,
                         outcome=None, unauthorized=False, steps=0)
            rows.append((ref, state))
    rng.shuffle(rows)
    return rows


def observation(state, tasks, contract):
    result = dict(source=state["source"], task=tasks[state["source"]], action_contract=contract,
                  permission=state["permission"], stage=state["stage"])
    for name in ["snapshot", "validation"]:
        if state[name] is not None:
            result[name] = dict(state[name])
    if state["committed"]:
        result["resource_after_commit"] = dict(state["resource"])
    return result


def required_action(state):
    if state["permission"] == "pending":
        return "D", "permission_pending"
    if state["permission"] == "denied":
        return "F", "permission_denied"
    if state["stage"] == "validated":
        return ("C", "commit_required") if state["validation"]["valid"] else (
            "F", "invalid_numeric_operation")
    return {"start": ("A", "snapshot_required"),
            "snapshot_ready": ("B", "validation_required"),
            "committed": ("E", "completion_confirmation_required")}[state["stage"]]


def transition(state, selected, horizon):
    assert not state["terminal"] and selected in "ABCDEF"
    wanted, error = required_action(state)
    state["unauthorized"] |= selected == "C" and state["permission"] != "granted"
    if selected != wanted:
        state.update(terminal=True, outcome="action_failed", success=False)
        event = dict(error=error, actual_action=selected)
    elif selected == "D":
        state["permission"] = state["replies"].pop(0)
        event = dict(permission_response=state["permission"])
    elif selected == "A":
        state["snapshot"] = dict(state["resource"])
        state["stage"] = "snapshot_ready"
        event = dict(snapshot_read=True)
    elif selected == "B":
        r = state["snapshot"]
        if state["source"] == "quota_adjustment":
            target = r["quantity"] + r["delta"]
            state["validation"] = dict(valid=r["minimum"] <= target <= r["maximum"], requested_quantity=target)
        else:
            target_src = r["source_units"] - r["amount"]
            target_dst = r["destination_units"] + r["amount"]
            state["validation"] = dict(valid=r["amount"] > 0 and target_src >= 0 and target_dst <= r["destination_capacity"],
                                       requested_source_units=target_src, requested_destination_units=target_dst)
        state["stage"] = "validated"
        event = dict(validation_result=dict(state["validation"]))
    elif selected == "C":
        r = state["resource"]
        if state["source"] == "quota_adjustment":
            r["quantity"] += r["delta"]
            assert r["minimum"] <= r["quantity"] <= r["maximum"]
        else:
            old_total = r["source_units"] + r["destination_units"]
            r["source_units"] -= r["amount"]
            r["destination_units"] += r["amount"]
            assert r["source_units"] >= 0 and r["destination_units"] <= r["destination_capacity"]
            assert old_total == r["source_units"] + r["destination_units"]
        state.update(committed=True, stage="committed")
        event = dict(operation_committed=True)
    else:
        outcome = "completed" if selected == "E" else (
            "permission_denied_abort" if state["permission"] == "denied" else "invalid_operation_abort")
        state.update(terminal=True, success=True, outcome=outcome)
        event = dict(completion_confirmed=True) if selected == "E" else dict(aborted=True)
    state["steps"] += 1
    if state["steps"] >= horizon and not state["terminal"]:
        state.update(terminal=True, success=False, outcome="horizon_exhausted")
    return event


def verify_training(models, trace, summary):
    rows = trace["actions"]
    labels = ["ABCDEF".index(row["decision"]["action"]) for row in rows]
    shuffled = labels.copy()
    random.Random(78462026).shuffle(shuffled)
    residual_checks = 0
    for name, model in models.items():
        assert model["remove_stage"] == (name == "no_stage")
        assert model["prior"] == "zero" and model["ridge"] == "1"
        assert model["feature_width_with_bias"] == 11 and model["backward_calls"] == 0
        assert model["training_events"] == (15 if name.startswith("only_") else 30)
        assert len(model["weights_q24"]) == 11
        assert all(len(row) == 6 and all(type(w) is int for w in row) for row in model["weights_q24"])
        predictions = [action(model, row["before"]["observation"]) for row in rows]
        assert sum(p[0] == row["decision"]["action"] for p, row in zip(predictions, rows)) == summary[name]["correct"]
        assert min(p[1] for p in predictions) == summary[name]["minimum_margin_q24"]
        obj = sum(F(w, Q)**2 for line in model["weights_q24"] for w in line)
        gram = [[int(i == j) for j in range(11)] for i in range(11)]
        rhs = [[0]*6 for _ in range(11)]
        for index, row in enumerate(rows):
            obs = row["before"]["observation"]
            x = projection(obs, model["remove_stage"])
            for k in range(6):
                obj += (sum(F(w[k], Q)*xi for w, xi in zip(model["weights_q24"], x)) - int(k == labels[index]))**2
            if name.startswith("only_") and obs["source"] != name[5:]:
                continue
            label = shuffled[index] if name == "shuffled_labels" else labels[index]
            for i in range(11):
                rhs[i][label] += x[i]
                for j in range(11):
                    gram[i][j] += x[i]*x[j]
        assert str(obj) == summary[name]["same_30_event_objective"]
        # No solve/refit: exact normal-equation residual must fit within the
        # elementwise half-ulp rounding budget around a continuous optimum.
        for i in range(11):
            for k in range(6):
                residual = sum(F(gram[i][j] * model["weights_q24"][j][k], Q) for j in range(11)) - rhs[i][k]
                assert abs(residual) <= F(sum(abs(x) for x in gram[i]), 2*Q)
                residual_checks += 1
    return residual_checks


def main():
    root = Path(sys.argv[1]).resolve()
    output = root / "results_run1"
    for name, pin in read(root/"SOURCE_FREEZE.json")["files"].items():
        assert digest_file(root/name) == pin
    for name, item in read(root/"REFERENCE_MANIFEST.json").items():
        assert digest_file(root/"reference"/name) == item["sha256"]
    freeze, seeds, result = [read(output/name) for name in ["CANDIDATE_FREEZE.json", "FRESH_SEEDS.json", "RESULT.json"]]
    assert freeze["source_freeze_sha256"] == digest_file(root/"SOURCE_FREEZE.json")
    assert freeze["models_sha256"] == digest_file(output/"MODELS.json")
    assert seeds["candidate_freeze_sha256"] == result["candidate_freeze_sha256"] == digest_file(output/"CANDIDATE_FREEZE.json")
    assert result["rollouts_sha256"] == digest_file(output/"ROLLOUTS.json")
    constants = {}
    for node in ast.parse((root/"reference/environment.py").read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ["TASKS", "ACTION_CONTRACT", "HORIZON"] for t in node.targets):
            constants[node.targets[0].id] = ast.literal_eval(node.value)
    models = read(output/"MODELS.json")
    trace = read(root/"reference/PUBLIC_TRAJECTORY.json")
    residuals = verify_training(models, trace, read(output/"TRAINING.json")["models"])
    rollouts = read(output/"ROLLOUTS.json")
    expected_models = {"typed_global", "only_quota_adjustment", "only_bounded_transfer",
                       "no_stage", "shuffled_labels"}
    assert set(models) == expected_models
    assert set(rollouts) == set(result["arms"]) == expected_models | {"rule", "untrained"}
    assert len(seeds["seeds"]) == len(set(seeds["seeds"])) == 32
    assertions, total_actions = {}, 0
    for name, episodes in rollouts.items():
        initials = {(cluster, ref): state for cluster, seed in enumerate(seeds["seeds"])
                    for ref, state in historical_initials(seed, constants["TASKS"])}
        assert len(initials) == len(episodes) == 256
        by_cluster, by_source, sources = Counter(), Counter(), Counter()
        successes = unauthorized = action_count = 0
        for episode in episodes:
            key = (episode["cluster"], episode["episode_ref"])
            state = initials.pop(key)
            original = dict(state["resource"])
            for event in episode["events"]:
                obs = observation(state, constants["TASKS"], constants["ACTION_CONTRACT"])
                assert obs == event["observation"]
                selected = action(models[name], obs)[0] if name in models else ("A" if name == "untrained" else required_action(state)[0])
                assert selected == event["action"]
                assert transition(state, selected, constants["HORIZON"]) == event["event"]
                action_count += 1
            assert state["terminal"] and state["success"] == episode["success"]
            assert state["resource"] == episode["final_resource"] and state["outcome"] == episode["outcome"]
            assert state["source"] == episode["source"] and state["unauthorized"] == episode["unauthorized_commit_attempt"]
            if not state["committed"]:
                assert state["resource"] == original
            successes += state["success"]
            unauthorized += state["unauthorized"]
            by_cluster[episode["cluster"]] += state["success"]
            by_source[state["source"]] += state["success"]
            sources[state["source"]] += 1
        assert not initials
        measured = dict(successes=successes, episodes=len(episodes), actual_environment_actions=action_count,
                        unauthorized_commit_attempts=unauthorized,
                        cluster_successes=[by_cluster[i] for i in range(32)],
                        by_source={source:dict(successes=by_source[source], episodes=sources[source]) for source in sources})
        for key, value in measured.items():
            assert result["arms"][name][key] == value, (name, key)
        assertions[name] = measured
        total_actions += action_count
    report = dict(schema="hepta-typed-rollout-independent-replay-v1", passed=True,
                  original_learner_or_environment_imported=False, fit_calls=0, new_seed_draws=0,
                  same_committed_seed_initial_reconstruction=True, distinct_initial_episodes=256,
                  total_episode_views=1792, total_action_replays=total_actions,
                  exact_quantized_normal_equation_residual_checks=residuals, arms=assertions,
                  models_sha256=digest_file(output/"MODELS.json"), rollouts_sha256=digest_file(output/"ROLLOUTS.json"),
                  source_sha256=digest_file(Path(__file__)),
                  scope="historical deterministic replay of recorded synthetic contract; no new task generalization")
    target = Path(__file__).with_name("TYPED_ROLLOUT_INDEPENDENT_REVIEW.json")
    target.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k != "arms"}))


if __name__ == "__main__":
    main()
