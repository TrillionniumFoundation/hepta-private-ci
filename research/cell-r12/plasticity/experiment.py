"""Pre-audit selection and randomized, reset-snapshot audit; never auto-tune on audit."""
import argparse
import base64
import copy
import gzip
import hashlib
import json
import math
import pathlib
import platform
import time
import uuid

import numpy as np

from model import (ALPHAS, CAP, DIM, OPERATORS, TASKS, TRACES, WIDTHS, digest,
                   empty_snapshot, execute_episode, mutate, operation_bounds, seed_for)

CONDITIONS = ("adaptive", "fixed_author", "direct_search", "fixed_dictionary", "handwritten")
LESIONS = ("no_perception", "no_memory", "no_specialist", "no_differentiation",
           "no_author", "no_margin", "no_learning")
PROFILES = {"development": (3, 2, 4, 4), "registered": (10, 4, 12, 12)}


def source_manifest():
    injected = globals().get("BUNDLED_SOURCE_HASHES")
    if injected is not None:
        return injected
    folder = pathlib.Path(__file__).resolve().parent
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
            for name in ("model.py", "experiment.py", "prepare_audit.py", "payload.py", "merge.py")}


def packed(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return base64.b85encode(gzip.compress(data, mtime=0)).decode()


def unpacked(value):
    return json.loads(gzip.decompress(base64.b85decode(value)))


def account(total, result):
    for key, value in result["op_counts"].items():
        total[key] = total.get(key, 0) + value
    total["seconds"] = total.get("seconds", 0.) + result["seconds"]
    total["episodes"] = total.get("episodes", 0) + 1


def run_block(snapshot, seeds, inherit, costs, epsilon):
    state, scores = copy.deepcopy(snapshot), []
    for seed in seeds:
        result = execute_episode(state, snapshot["task"], seed, epsilon=epsilon, record=False)
        account(costs, result)
        scores.append(result["reward_01"])
        if inherit:
            state = result["final_snapshot"]
    return state, scores


def select(task, replicate, profile, include_lesions=False, conditions=None):
    root_episodes, generations, train_n, selection_n = PROFILES[profile]
    namespace = "R12/control/" + profile + "/v1"
    seed = lambda stage, g, i: seed_for(namespace, task, replicate, stage, g, i)
    initial = empty_snapshot(task)
    root_cost = {}
    initial, _ = run_block(initial, [seed("root", 0, i) for i in range(root_episodes)], True, root_cost, .1)
    allowed = CONDITIONS + LESIONS
    if conditions is None:
        conditions = allowed if include_lesions else CONDITIONS
    elif not conditions or len(set(conditions)) != len(conditions) or not set(conditions) <= set(allowed):
        raise ValueError("condition subset must contain distinct registered conditions")
    conditions = tuple(c for c in allowed if c in conditions)
    output = {"task": task, "replicate": replicate, "profile": profile,
              "conditions": {}, "root_cost": root_cost, "physical_root_cost": root_cost,
              "root_snapshot_digest": digest(initial), "condition_subset": list(conditions),
              "seed_namespace": namespace, "selection_records": []}
    for condition in conditions:
        parent, costs = copy.deepcopy(initial), dict(root_cost)
        if condition == "handwritten":
            parent = empty_snapshot(task)
            parent["controller"] = "state_feedback"
            output["conditions"][condition] = {"snapshot_digest": digest(parent), "snapshot": packed(parent),
                "cost": {"seconds": 0., "episodes": 0, "env_steps": 0}, "centers": 0,
                "root_cost_included": {},
                "program": {"controller": "state_feedback"}}
            continue
        if condition in LESIONS:
            parent["role"] = condition
        if condition == "fixed_dictionary":
            rich = empty_snapshot(task, rich=True)
            # Same copied base weights. Extra coordinates start at zero in every arm.
            rich["weights"], rich["memory"] = parent["weights"], parent["memory"]
            parent = rich
        for generation in range(generations):
            rng = np.random.default_rng(seed("proposal", generation, 0))
            if condition in ("fixed_author", "no_author"):
                chosen = [(3 * generation + i) % len(OPERATORS) for i in range(3)]
            elif condition in ("direct_search", "fixed_dictionary"):
                chosen = list(map(int, rng.choice(len(OPERATORS), 3, replace=False)))
            else:
                # Adaptive mutation scheduling is an ordinary bandit baseline family.
                # It does not justify a claim of unrestricted recursive improvement.
                counts, sums = parent["author_count"], parent["author_sum"]
                priority = [(float("inf") if c == 0 else sums[i] / c + .25 * math.sqrt(math.log(2 + sum(counts)) / c), -i)
                            for i, c in enumerate(counts)]
                chosen = sorted(range(len(OPERATORS)), key=lambda i: priority[i], reverse=True)[:3]
            candidates = [("identity", copy.deepcopy(parent), 0)]
            for index in chosen:
                operator = OPERATORS[index]
                child, work = mutate(parent, operator)
                if condition in ("direct_search", "fixed_dictionary"):
                    child["program"] = {"alpha": float(rng.choice(ALPHAS)), "trace": float(rng.choice(TRACES)),
                                        "width": float(rng.choice(WIDTHS))}
                candidates.append((operator, child, work))
            scores, trained = [], []
            for operator, child, work in candidates:
                costs["birth_distance_coordinates"] = costs.get("birth_distance_coordinates", 0) + work
                state, train_scores = run_block(child, [seed("train", generation, i) for i in range(train_n)],
                                                True, costs, .1)
                _, evaluation = run_block(state, [seed("selection", generation, i) for i in range(selection_n)],
                                          False, costs, .05)
                value = float(np.mean(evaluation))
                trained.append(state)
                scores.append(value)
                output["selection_records"].append({"condition": condition, "generation": generation,
                    "operator": operator, "parent_digest": digest(parent), "candidate_start_digest": digest(child),
                    "trained_digest": digest(state), "train_mean": float(np.mean(train_scores)),
                    "selection_scores": evaluation, "centers": len(state["centers"]), "program": state["program"]})
            winner = max(range(len(scores)), key=lambda i: (scores[i], -i))
            # This is a development heuristic. Only the separate audit can certify utility.
            margin = 0. if condition == "no_margin" else .01
            if scores[winner] < scores[0] + margin:
                winner = 0
            next_parent = trained[winner]
            for i, operator in enumerate(chosen, start=1):
                next_parent["author_sum"][operator] += scores[i] - scores[0]
                next_parent["author_count"][operator] += 1
            next_parent["generation"] = generation + 1
            parent = next_parent
            output["selection_records"].append({"condition": condition, "generation": generation,
                "adopted": candidates[winner][0], "winner": winner, "selection_means": scores,
                "successor_digest": digest(parent)})
        output["conditions"][condition] = {"snapshot_digest": digest(parent), "snapshot": packed(parent),
            "cost": costs, "root_cost_included": dict(root_cost),
            "centers": len(parent["centers"]), "program": parent["program"]}
    return output


def audit(selection, plan, checkpoint=None, trial_start=0, trial_stop=None):
    """One randomized complete episode per comparison and trial; no unseen-arm credit."""
    if selection["profile"] != "registered":
        raise ValueError("development snapshots cannot enter the registered audit")
    task, replicate = selection["task"], selection["replicate"]
    if (task, replicate) != (plan["task"], plan["replicate"]):
        raise ValueError("plan/snapshot mismatch")
    rows = []
    comparisons = set(selection["conditions"]) - {"adaptive"}
    ordered_comparisons = [c for c in CONDITIONS + LESIONS if c != "adaptive"]
    if comparisons != set(ordered_comparisons) or plan["n_per_comparison"] != 512:
        raise ValueError("registered audit requires all comparisons and 512 trials each")
    expected_ids = {f"{task}/{replicate}/{c}/{i}" for c in comparisons for i in range(plan["n_per_comparison"])}
    if (len(plan["trials"]) != len(expected_ids)
            or {r["episode_id"] for r in plan["trials"]} != expected_ids
            or any(r["coin"] not in (0, 1) or not 0 <= r["seed"] < 2 ** 64 for r in plan["trials"])):
        raise ValueError("invalid or incomplete audit plan")
    for k, row in enumerate(plan["trials"]):
        control = ordered_comparisons[k % len(ordered_comparisons)]
        if row["comparison"] != control or row["episode_id"] != f"{task}/{replicate}/{control}/{k // len(ordered_comparisons)}":
            raise ValueError("the predeclared interleaved trial order changed")
    trial_stop = len(plan["trials"]) if trial_stop is None else trial_stop
    if not 0 <= trial_start < trial_stop <= len(plan["trials"]):
        raise ValueError("invalid trial interval")
    cache = {}
    for control, value in selection["conditions"].items():
        if control == "adaptive":
            continue
        snapshots = [unpacked(value["snapshot"]), unpacked(selection["conditions"]["adaptive"]["snapshot"])]
        for arm, state in enumerate(snapshots):
            name = "adaptive" if arm else control
            if digest(state) != selection["conditions"][name]["snapshot_digest"]:
                raise ValueError("snapshot digest mismatch")
        cache[control] = snapshots
    if checkpoint is not None:
        checkpoint({"task": task, "replicate": replicate, "n_per_comparison": plan["n_per_comparison"],
                    "trial_interval": [trial_start, trial_stop], "plan_total_trials": len(plan["trials"]),
                    "episode_operation_bounds": operation_bounds(task), "rows": []})
    for trial in plan["trials"][trial_start:trial_stop]:
        control, coin, env_seed = trial["comparison"], trial["coin"], trial["seed"]
        snapshots = cache[control]
        result = execute_episode(snapshots[coin], task, env_seed)
        result.pop("final_snapshot")
        result.update(episode_id=trial["episode_id"], comparison=control, coin=coin,
                      propensity=.5, seed=env_seed, snapshot_digest=digest(snapshots[coin]),
                      g=(2 * coin - 1) * (2 * result["reward_01"] - 1))
        rows.append(result)
        if checkpoint is not None and len(rows) % 64 == 0:
            checkpoint({"task": task, "replicate": replicate, "n_per_comparison": plan["n_per_comparison"],
                        "trial_interval": [trial_start, trial_stop], "plan_total_trials": len(plan["trials"]),
                        "episode_operation_bounds": operation_bounds(task), "rows": rows})
    return {"task": task, "replicate": replicate, "n_per_comparison": plan["n_per_comparison"],
            "trial_interval": [trial_start, trial_stop], "plan_total_trials": len(plan["trials"]),
            "episode_operation_bounds": operation_bounds(task), "rows": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("selection", "audit"), default="selection")
    parser.add_argument("--profile", choices=PROFILES, default="development")
    parser.add_argument("--task", choices=TASKS, default="CartPole-v1")
    parser.add_argument("--replicate", type=int, default=0)
    parser.add_argument("--include-lesions", action="store_true")
    parser.add_argument("--conditions", nargs="+", choices=CONDITIONS + LESIONS)
    parser.add_argument("--selection", type=pathlib.Path)
    parser.add_argument("--selection-sha256")
    parser.add_argument("--plan", type=pathlib.Path)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--trial-start", type=int, default=0)
    parser.add_argument("--trial-stop", type=int)
    parser.add_argument("--artifact", type=pathlib.Path, default=pathlib.Path("result.json"))
    args = parser.parse_args()
    started = time.perf_counter()
    sources = source_manifest()
    execution_id = uuid.uuid4().hex
    if args.phase == "selection":
        if args.conditions is not None and args.include_lesions:
            raise ValueError("use either an explicit condition subset or --include-lesions")
        result = select(args.task, args.replicate, args.profile, args.include_lesions, args.conditions)
    else:
        data = args.selection.read_bytes()
        if hashlib.sha256(data).hexdigest() != args.selection_sha256:
            raise ValueError("the pre-audit selection file is not the sealed byte sequence")
        selection = json.loads(data)
        if selection["sources"] != sources or selection["numpy"] != np.__version__:
            raise ValueError("selection and audit engine source digests differ")
        plan_data = args.plan.read_bytes()
        if hashlib.sha256(plan_data).hexdigest() != args.plan_sha256:
            raise ValueError("the randomization plan is not the sealed byte sequence")
        plan = json.loads(plan_data)
        if plan["selection_sha256"] != args.selection_sha256:
            raise ValueError("plan bound to another snapshot set")
        def checkpoint(partial):
            partial.update(selection_sha256=args.selection_sha256, plan_sha256=args.plan_sha256)
            record = {"phase": "audit", "complete": False, "sources": sources,
                      "execution_id": execution_id,
                      "python": platform.python_version(), "numpy": np.__version__,
                      "elapsed_seconds": time.perf_counter() - started, "result": partial}
            temporary = args.artifact.with_name(args.artifact.name + "." + execution_id + ".tmp")
            temporary.write_text(json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
            temporary.replace(args.artifact)
        result = audit(selection["result"], plan, checkpoint, args.trial_start, args.trial_stop)
        result["selection_sha256"] = args.selection_sha256
        result["plan_sha256"] = args.plan_sha256
    if source_manifest() != sources:
        raise ValueError("source files changed during execution; this run cannot be sealed")
    artifact = {"phase": args.phase, "complete": True, "sources": sources, "python": platform.python_version(), "numpy": np.__version__,
                "execution_id": execution_id,
                "elapsed_seconds": time.perf_counter() - started, "result": result}
    temporary = args.artifact.with_name(args.artifact.name + "." + execution_id + ".tmp")
    temporary.write_text(json.dumps(artifact, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    temporary.replace(args.artifact)
    print(json.dumps({"phase": args.phase, "task": result["task"], "replicate": result["replicate"],
                      "elapsed_seconds": artifact["elapsed_seconds"], "artifact": str(args.artifact),
                      "artifact_sha256": hashlib.sha256(args.artifact.read_bytes()).hexdigest()}), flush=True)


if __name__ == "__main__":
    main()
