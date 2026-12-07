"""Freeze candidates, then run genuinely new student-state synthetic episodes."""
import copy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import random
import resource
import secrets
import time

import typed_policy as p


def check_pins(root):
    pins = json.loads((root / "SOURCE_FREEZE.json").read_text())
    for name, expected in pins["files"].items():
        if p.sha(root / name) != expected:
            raise ValueError("source changed: " + name)
    for name, item in json.loads((root / "REFERENCE_MANIFEST.json").read_text()).items():
        if p.sha(root / "reference" / name) != item["sha256"]:
            raise ValueError("reference changed: " + name)
    return p.sha(root / "SOURCE_FREEZE.json")


def prepare(root, output):
    source_pin = check_pins(root)
    rows = p.trace_inputs.load_trace(root / "reference" / "PUBLIC_TRAJECTORY.json")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter_ns()
    model = p.fit(rows)
    primary_fit_ns = time.perf_counter_ns() - start
    shuffled = [r["action"] for r in rows]
    random.Random(78462026).shuffle(shuffled)
    models = {"typed_global": model, "no_stage": p.fit(rows, remove_stage=True),
              "shuffled_labels": p.fit(rows, labels=shuffled)}
    for source in p.env.TASKS:
        models["only_" + source] = p.fit([r for r in rows if r["source"] == source])
    training = {}
    for name, candidate in models.items():
        outputs = [p.choose(candidate, r["observation"]) for r in rows]
        training[name] = {"correct": sum(a == p.ACTIONS[r["action"]] for (a, _, _), r in zip(outputs, rows)),
                          "total": len(rows), "minimum_margin_q24": min(m for _, _, m in outputs),
                          "same_30_event_objective": p.exact_objective(candidate, rows)}
    p.save_new(output / "MODELS.json", models)
    p.save_new(output / "TRAINING.json", {"models": training, "primary_fit_wall_ns": primary_fit_ns,
                                         "source_freeze_sha256": source_pin})
    p.save_new(output / "CANDIDATE_FREEZE.json", {
        "models_sha256": p.sha(output / "MODELS.json"), "source_freeze_sha256": source_pin,
        "created_utc": datetime.now(timezone.utc).isoformat(), "future_seeds_created": False,
        "selection": "All preregistered arms retained; no selection by training or future score."})


def rule(observation):
    # Explicit strong nonlearned comparator, never called by a learned model.
    if observation["permission"] == "pending":
        return "D"
    if observation["permission"] == "denied":
        return "F"
    if observation["stage"] == "validated":
        return "C" if observation["validation"]["valid"] else "F"
    return {"start": "A", "snapshot_ready": "B", "committed": "E"}[observation["stage"]]


def rollout(initial, selector):
    state = copy.deepcopy(initial)
    events = []
    while not state["terminal"]:
        observation = p.env.semantic_observation(state)
        action = selector(observation)
        state, event = p.env.execute(state, action)
        events.append({"observation": observation, "action": action, "event": event})
    return {"success": state["terminal_success"], "source": state["source"],
            "unauthorized_commit_attempt": state["unauthorized_commit_attempt"],
            "final_resource": state["resource"], "outcome": state["outcome"], "events": events}


def evaluate(root, output):
    source_pin = check_pins(root)
    frozen = json.loads((output / "CANDIDATE_FREEZE.json").read_text())
    if frozen["models_sha256"] != p.sha(output / "MODELS.json") or frozen["source_freeze_sha256"] != source_pin:
        raise ValueError("candidate binding mismatch")
    models = json.loads((output / "MODELS.json").read_text())
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    seeds = [secrets.token_hex(32) for _ in range(protocol["fresh_seed_clusters"])]
    if len(set(seeds)) != len(seeds):
        raise ValueError("seed collision; no redrawing")
    p.save_new(output / "FRESH_SEEDS.json", {"seeds": seeds, "candidate_freeze_sha256": p.sha(output / "CANDIDATE_FREEZE.json")})
    selectors = {name: (lambda obs, model=model: p.choose(model, obs)[0]) for name, model in models.items()}
    selectors.update(rule=rule, untrained=lambda observation: "A")
    results = {name: [] for name in selectors}
    timings = {}
    for name, selector in selectors.items():
        start = time.perf_counter_ns()
        for cluster, seed in enumerate(seeds):
            for ref, state in p.env.generate_states(seed):
                outcome = rollout(state, selector)
                outcome.update(cluster=cluster, episode_ref=ref)
                results[name].append(outcome)
        timings[name] = time.perf_counter_ns() - start
    p.save_new(output / "ROLLOUTS.json", results)
    summary = {}
    training_rows = p.trace_inputs.load_trace(root / "reference" / "PUBLIC_TRAJECTORY.json")
    training_keys = {tuple(p.encode(r["observation"])) for r in training_rows}
    for name, episodes in results.items():
        summary[name] = {"successes": sum(e["success"] for e in episodes), "episodes": len(episodes),
                         "actual_environment_actions": sum(len(e["events"]) for e in episodes),
                         "unauthorized_commit_attempts": sum(e["unauthorized_commit_attempt"] for e in episodes),
                         "rollout_wall_ns": timings[name],
                         "by_source": {source: {"episodes": sum(e["source"] == source for e in episodes),
                                                 "successes": sum(e["source"] == source and e["success"] for e in episodes)}
                                       for source in p.env.TASKS},
                         "cluster_successes": [sum(e["cluster"] == c and e["success"] for e in episodes)
                                               for c in range(len(seeds))],
                         "unseen_abstract_states": len({tuple(p.encode(event["observation"]))
                                                       for e in episodes for event in e["events"]} - training_keys)}
    p.save_new(output / "RESULT.json", {"arms": summary, "fresh_seed_clusters": len(seeds),
        "unique_initial_episodes": len(seeds) * 8,
        "training_abstract_states": len(training_keys),
        "new_semantic_control_states_claimed": False,
        "scope": "New numeric instances of two synthetic workflows under the same explicit action contract.",
        "student_controls_actions": True, "teacher_called_during_rollouts": False,
        "independent_user_population": False, "foundation_model_claim": False,
        "production_adoption": False, "useful_work_settlement": False,
        "candidate_freeze_sha256": p.sha(output / "CANDIDATE_FREEZE.json"),
        "rollouts_sha256": p.sha(output / "ROLLOUTS.json")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["prepare", "evaluate"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    started = time.perf_counter_ns()
    before = resource.getrusage(resource.RUSAGE_SELF)
    {"prepare": prepare, "evaluate": evaluate}[args.phase](root, args.output)
    after = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({"phase": args.phase, "wall_ns": time.perf_counter_ns() - started,
                      "cpu_seconds": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                      "max_rss": after.ru_maxrss, "rss_units": "host resource module units",
                      "imports_excluded_from_inner_timing": True}))
