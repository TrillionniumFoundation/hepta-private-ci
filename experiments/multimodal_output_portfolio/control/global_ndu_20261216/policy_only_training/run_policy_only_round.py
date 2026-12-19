"""One prospective teacher round:512 train trajectories, one update, fresh1024 pairs."""
import argparse
from dataclasses import asdict
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import types

IO_BLOB = "943b83f506a8e675779f417389ab141aebca1e23"
ETA, CENTER, RATE = 0.7, 0.0, 1.0
TRAIN_SEED, EVAL_SEED = 2026121701, 2026121702
P, TRAIN_M, EVAL_M = 16, 32, 64


def admitted_io():
    path = Path(__file__).resolve().with_name("round_io.py")
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob != IO_BLOB:
        raise RuntimeError("round_io source identity differs")
    module = types.ModuleType("_policy_round_io")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module, raw


def npz(store, np, name, **arrays):
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    store.raw(name, buffer.getvalue())


def array_ids(np, support, arrays):
    return {name: {**support.identity(np.ascontiguousarray(value).tobytes()),
                   "shape": list(value.shape), "dtype": str(value.dtype)}
            for name, value in arrays.items()}


def checkpoint(store, support, deadline, phase, completed, location=None):
    memory = support.memory_observation()
    store.replace_status("progress.json", {"phase": phase, "completed": completed,
        "location": location, "monotonic": time.monotonic(), "memory": memory})
    support.need(memory["ru_maxrss_bytes"] <= support.RSS_LIMIT, "observed peak RSS exceeds1GiB")
    support.need(time.monotonic() <= deadline, "round deadline exceeded")


def make_data(np):
    def grid(values):
        x = np.array([(a, b) for a in values for b in values], dtype=np.float64)
        y = np.zeros((P, 4), dtype=np.float64)
        for i, (a, b) in enumerate(x):
            y[i, 2*int(a > 0)+int(b > 0)] = 1.0
        return x, y
    train_x, train_y = grid((-0.75, -0.25, 0.25, 0.75))
    test_x, test_y = grid((-0.875, -0.375, 0.375, 0.875))
    return {"train_prompt": train_x, "train_target": train_y,
            "heldout_prompt": test_x, "heldout_target": test_y}


def draw_bases(np, store, support, label, seed, replicas, horizon):
    generator = np.random.Generator(np.random.PCG64(seed))
    before = json.loads(json.dumps(generator.bit_generator.state))
    shape = (P, replicas, horizon)
    arrays = {"action_uniform": generator.random(shape, dtype=np.float64),
              "normal": generator.standard_normal(shape, dtype=np.float64),
              "exponential": generator.standard_exponential(shape, dtype=np.float64)}
    # Save raw draws/state before any domain validation. Never clip or resample.
    npz(store, np, label+".bases.npz", **arrays)
    record = {"seed": seed, "bit_generator": "PCG64", "state_before": before,
              "state_after": generator.bit_generator.state,
              "arrays": array_ids(np, support, arrays)}
    store.json(label+".rng.json", record)
    support.need(all(np.isfinite(v).all() for v in arrays.values()), "nonfinite RNG output")
    support.need(((arrays["action_uniform"] > 0) & (arrays["action_uniform"] < 1)).all()
                 and (arrays["exponential"] > 0).all(), "invalid finite RNG endpoint; no redraw")
    return arrays, record


def collect_serial(theta, prompts, bases, *, torch, api, profile, identity,
                   store, support, deadline, label, static=False):
    replicas = 1 if static else bases["normal"].shape[1]
    outputs, logs, discounts, costs, calls, histories = [], [], [], [], [], []
    total_calls, completed, location, actor_pending = {}, 0, None, False
    with store.trace(label+".trace.jsonl") as stream:
        try:
            for p in range(P):
                row = [[] for _ in range(6)]
                for m in range(replicas):
                    location = {"prompt": p, "replica": m}
                    support.need(time.monotonic() <= deadline, "deadline exhausted before next actor call")
                    support.need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024 <= support.RSS_LIMIT,
                                 "RSS already exceeded before next actor call")
                    kwargs = {} if static else {
                        name: torch.from_numpy(value[p:p+1, m:m+1, :])
                        for name, value in bases.items()}
                    actor_pending = True
                    one = api.collect_held_clock_features(theta, prompts[p:p+1], profile,
                        identity, static_stop=static, **kwargs)
                    actor_pending = False
                    history = one.histories[0][0]
                    call_row = one.identity["actual_reference_calls_by_prompt"][0]
                    store.append_trace(stream, {"prompt": p, "replica": m,
                        "emission": one.emissions[0, 0].tolist(),
                        "policy_log_density": float(one.policy_log_density[0, 0].detach()),
                        "terminal_discount": float(one.terminal_discount[0, 0]),
                        "discounted_cost": float(one.discounted_cost[0, 0]),
                        "policy_calls": int(one.policy_calls[0, 0]), "history": history,
                        "actual_reference_calls": call_row})
                    for key, value in call_row.items():
                        total_calls[key] = total_calls.get(key, 0)+value
                    for target, value in zip(row[:5], (
                            one.emissions[0, 0], one.policy_log_density[0, 0],
                            one.terminal_discount[0, 0], one.discounted_cost[0, 0],
                            one.policy_calls[0, 0])):
                        target.append(value)
                    row[5].append(history)
                    completed += 1
                os.fsync(stream.fileno())
                checkpoint(store, support, deadline, label, completed, location)
                for target, values in zip((outputs, logs, discounts, costs, calls), row[:5]):
                    target.append(torch.stack(values))
                histories.append(row[5])
        except Exception:
            store.json(label+".collection_failure.json", {
                "completed": completed, "failing_or_last_location": location,
                "failing_input_bases_retained": bases is not None,
                "actor_call_did_not_return": actor_pending,
                "unreturned_internal_actor_trace": "not available; inputs and completed-call prefix are retained",
                "traceback": traceback.format_exc()})
            raise
    support.need(completed == P*replicas, "incomplete cohort")
    provenance = dict(identity, actual_reference_calls=total_calls,
                      collection_batching="one original actor call per trajectory",
                      no_encoder_cache_across_trajectories=True)
    result = api.PolicyBatch(torch.stack(outputs), torch.stack(logs), torch.stack(discounts),
        torch.stack(costs), torch.stack(calls), theta.detach().clone(), histories, provenance)
    store.json(label+".collection.json", {"trajectories": completed,
        "actual_reference_calls": total_calls, "identity": provenance})
    return result


def evaluate(batch, targets, *, torch, np, feature_api, store, support, label, bounds):
    quality = feature_api.squared_feature_alignment(batch.emissions, targets)
    reward = batch.terminal_discount*quality-batch.discounted_cost
    support.need(torch.isfinite(reward).all().item() and
                 ((reward >= bounds[0]) & (reward <= bounds[1])).all().item(),
                 "evaluation reward outside fixed bounds")
    r = reward.detach().numpy().copy()
    utility = -np.expm1(-ETA*(r-CENTER))/ETA
    partition = np.exp(-ETA*r)
    support.need(np.isfinite(utility).all() and np.isfinite(partition).all(), "nonfinite evaluation")
    npz(store, np, label+".scores.npz", emission=batch.emissions.numpy(), quality=quality.numpy(),
        return_value=r, utility=utility, partition=partition,
        discounted_cost=batch.discounted_cost.numpy(), terminal_discount=batch.terminal_discount.numpy(),
        policy_calls=batch.policy_calls.numpy(), policy_log_density=batch.policy_log_density.numpy())
    summary = {"worlds": int(r.size), "quality_mean": float(quality.mean()),
        "cost_mean": float(batch.discounted_cost.mean()), "return_mean": float(r.mean()),
        "utility_mean": float(utility.mean()), "partition_mean": float(partition.mean()),
        "CE_plugin_descriptive_only": -math.log(float(partition.mean()))/ETA,
        "policy_calls": int(batch.policy_calls.sum()),
        "actual_reference_calls": batch.identity["actual_reference_calls"]}
    store.json(label+".summary.json", summary)
    return utility, summary


def experiment(args, support, store, result):
    root = args.control_root.resolve(strict=True)
    source, before = support.source_bytes(root)
    own = Path(__file__).resolve()
    support.need(own == root/"global_ndu_20261216/policy_only_training/run_policy_only_round.py",
                 "entry must be inside the admitted source snapshot")
    entry_raw, helper_raw = own.read_bytes(), own.with_name("round_io.py").read_bytes()
    store.json("source_before.json", {"core_and_contracts": before,
        "entry": support.identity(entry_raw), "round_io": support.identity(helper_raw)})
    support.need(sys.version_info[:3] == (3, 12, 16) and sys.flags.isolated == 1
                 and sys.flags.optimize == 0 and sys.platform == "linux"
                 and platform.machine() == "x86_64", "exact isolated CPU interpreter profile required")
    support.need(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) == 15,
                 "supervisor must establish single CPU/nice15 before import")
    support.need(all(os.environ.get(k) == v for k, v in support.THREADS.items()),
                 "thread environment must be fixed before import")
    store.json("resources_before_import.json", support.memory_observation())
    import numpy as np
    import torch
    support.need(np.__version__ == "2.4.6" and torch.__version__ == "2.14.1+cpu"
                 and torch.version.cuda is None, "exact CPU package versions required")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    support.need(not torch.is_autocast_enabled("cpu"), "CPU autocast is outside this F64 profile")
    store.json("runtime.json", {"python": sys.version, "numpy": np.__version__,
        "torch": torch.__version__, "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(),
        "numpy_init": support.file_identity(Path(np.__file__)),
        "torch_init": support.file_identity(Path(torch.__file__)),
        "wheel_installation_provenance": "external exact CPU lock; versions alone do not attest all installed bytes",
        "resource_scope": "1GiB peak-RSS observation/rejection; neither an AS nor a cgroup guarantee"})
    loaded = support.load_core(root, source)
    checkpoint(store, support, args.deadline, "imports_admitted_before_rng", 0)
    actor, update, feature = [loaded[n] for n in
        ("budgeted_four_neuron", "policy_only_step", "held_clock_features")]
    profile = actor.BudgetProfile(gamma=1.0)
    bounds = profile.reward_bounds()
    data = make_data(np)
    npz(store, np, "task.npz", **data)
    theta = torch.zeros(147, dtype=torch.float64)
    theta[0], theta[3] = 1.0, 1.0
    theta[127:143].reshape(4, 4)[:, 3] = 4.0
    theta[143:147] = -2.0
    initial = theta.numpy().copy()
    frozen = np.ones(147, dtype=np.bool_)
    frozen[42:127] = False
    npz(store, np, "initial_parameters.npz", theta=initial, frozen_mask=frozen)
    task_record = {"profile": asdict(profile), "bounds": list(bounds), "mode": "joint_root",
        "eta": ETA, "center": CENTER, "learning_rate": RATE,
        "train_worlds": P*TRAIN_M, "heldout_worlds_per_stochastic_arm": P*EVAL_M,
        "task": "fixed_quadrant_teacher_four_feature_control",
        "natural_media": False, "data": array_ids(np, support, data),
        "frozen_psi": support.identity(initial[frozen].tobytes())}
    store.json("task_contract.json", task_record)
    identity = {"environment_id": feature.ENVIRONMENT_ID,
        "cost_contract_id": support.identity(support.encode(task_record["profile"]))["sha256"],
        "batch_id": "single_training_batch", "prompt_split_id": "fixed_train_grid16",
        "frozen_psi_sha256": task_record["frozen_psi"]["sha256"]}
    train_bases, train_rng = draw_bases(np, store, support, "train", TRAIN_SEED, TRAIN_M, profile.horizon)
    train_prompt = torch.from_numpy(data["train_prompt"])
    def collect(full_theta):
        return collect_serial(full_theta, train_prompt, train_bases, torch=torch, api=feature,
            profile=profile, identity=identity, store=store, support=support,
            deadline=args.deadline, label="train")
    proposal = update.propose_policy_only_step(theta, collect, feature.squared_feature_alignment,
        torch.from_numpy(data["train_target"]), scorer_id="fixed_four_feature_squared_alignment",
        prompt_weights=torch.full((P,), 1/P, dtype=torch.float64), mode="joint_root",
        eta=ETA, bounds=bounds, center=CENTER, learning_rate=RATE)
    candidate = proposal["candidate_theta"]
    candidate_array = candidate.numpy().copy()
    support.need(np.array_equal(initial[frozen], candidate_array[frozen])
                 and np.array_equal(theta.numpy(), initial), "frozen/incumbent parameter identity changed")
    npz(store, np, "proposal.npz", candidate=candidate_array, incumbent=initial,
        gradient=proposal["policy_loss_gradient"].numpy(), loss=proposal["loss"].numpy(),
        quality=proposal["external_quality"].numpy(), return_value=proposal["net_return"].numpy(),
        prompt_utility=proposal["sample_partition_utility"].numpy())
    store.json("candidate_frozen_before_evaluation.json", {
        "candidate": support.identity(candidate_array.tobytes()),
        "incumbent": support.identity(initial.tobytes()),
        "frozen_62_equal": True, "updates": 1,
        "nonzero_policy_loss_gradient_coordinates": int(np.count_nonzero(proposal["policy_loss_gradient"].numpy())),
        "monotonic": time.monotonic()})
    checkpoint(store, support, args.deadline, "candidate_frozen", P*TRAIN_M)
    del proposal  # Numeric proposal and complete traces are already retained on disk.
    # The evaluation RNG does not exist until candidate and incumbent are frozen on disk.
    eval_bases, eval_rng = draw_bases(np, store, support, "heldout", EVAL_SEED, EVAL_M, profile.horizon)
    utilities, summaries = {}, {}
    with torch.no_grad():
        for label, parameters, static in (("incumbent", theta, False),
                ("candidate", candidate, False), ("static_stop", theta, True)):
            eval_id = dict(identity, batch_id=label+"_fresh_evaluation", prompt_split_id="fixed_heldout_grid16")
            batch = collect_serial(parameters, torch.from_numpy(data["heldout_prompt"]),
                None if static else eval_bases, torch=torch, api=feature, profile=profile,
                identity=eval_id, store=store, support=support, deadline=args.deadline,
                label=label, static=static)
            if static:
                support.need(batch.policy_calls.sum().item() == 0, "static STOP invoked policy")
            utilities[label], summaries[label] = evaluate(batch, torch.from_numpy(data["heldout_target"]),
                torch=torch, np=np, feature_api=feature, store=store, support=support, label=label, bounds=bounds)
            del batch  # Do not retain one full evaluation history tree into the next arm.
    v = (-math.expm1(-ETA*bounds[1])+math.expm1(-ETA*bounds[0]))/ETA
    radius = 2*v*math.sqrt(math.log(1/0.025)/(2*P*EVAL_M))
    differences, comparisons = {}, {}
    for baseline in ("incumbent", "static_stop"):
        delta = utilities["candidate"]-utilities[baseline]
        differences[baseline] = delta
        comparisons[baseline] = {"utility_gain_mean": float(delta.mean()),
            "one_sided_delta": 0.025, "hoeffding_radius": radius,
            "statistical_lower_without_numeric_bound": float(delta.mean())-radius,
            "paired_numeric_error_bound": None, "accepted": False}
    npz(store, np, "paired_differences.npz", **differences)
    support.need(array_ids(np, support, train_bases) == train_rng["arrays"]
                 and array_ids(np, support, eval_bases) == eval_rng["arrays"], "RNG base arrays mutated")
    checkpoint(store, support, args.deadline, "completed_fixed_round", 512+1024+1024+16)
    result.update(complete=True, synthetic_training_round_complete=True,
        counts={"train": 512, "incumbent": 1024, "candidate": 1024, "static_stop": 16, "updates": 1},
        summaries=summaries, comparisons=comparisons,
        accepted=False, acceptance_reason="no_certified_paired_numeric_error_bound",
        natural_media=False, global_optimum_claimed=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--control-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--deadline", type=float, required=True)
    args = p.parse_args()
    support, _ = admitted_io()
    support.need(math.isfinite(args.deadline) and time.monotonic() < args.deadline, "valid future deadline required")
    support.need(args.output.absolute() == args.output.resolve(), "new canonical output required")
    store = support.Store(args.output)
    result = {"schema": "hepta.policy-only-single-round.v1", "complete": False,
              "accepted": False, "automatic_retries": 0, "started_monotonic": time.monotonic()}
    try:
        experiment(args, support, store, result)
    except Exception:
        result.update(complete=False, failure=traceback.format_exc())
        try:
            store.json("failure.json", {"traceback": result["failure"],
                "failed_worlds_are_not_dropped_or_resampled": True})
        except Exception:
            result["failure_publication_error"] = traceback.format_exc()
    finally:
        try:
            before_path = store.root/"source_before.json"
            if before_path.is_file():
                root = args.control_root.resolve(strict=True)
                after = {"core_and_contracts": {
                    name: support.file_identity(root/name) for name in support.CORE_PINS},
                    "entry": support.file_identity(Path(__file__).resolve()),
                    "round_io": support.file_identity(Path(__file__).resolve().with_name("round_io.py"))}
                store.json("source_after.json", after)
                support.need(after == json.loads(before_path.read_bytes()), "source bytes changed")
            memory = support.memory_observation()
            store.json("resources_final.json", memory)
            support.need(memory["ru_maxrss_bytes"] <= support.RSS_LIMIT, "peak RSS exceeded1GiB")
            inventory = store.inventory()
            store.json("artifact_inventory.json", inventory)
            result["artifact_inventory"] = store.records["artifact_inventory.json"]
            result["final_memory"] = memory
        except Exception:
            result.update(complete=False, synthetic_training_round_complete=False, finalization_failure=traceback.format_exc())
        result["finished_before_publication_monotonic"] = time.monotonic()
        if time.monotonic() > args.deadline:
            result.update(complete=False, synthetic_training_round_complete=False, deadline_exceeded=True)
        store.replace_status("round_result.json", result)
        if time.monotonic() > args.deadline:
            result.update(complete=False, synthetic_training_round_complete=False, deadline_exceeded=True)
            store.replace_status("round_result.json", result)
    print(json.dumps({"complete": result["complete"], "accepted": False,
                      "synthetic_training_only": True, "counts": result.get("counts")}))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
