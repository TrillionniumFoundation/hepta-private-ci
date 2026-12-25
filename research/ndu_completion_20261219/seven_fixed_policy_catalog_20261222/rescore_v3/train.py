"""One fixed, train-only, twelve-fit continuation after actual qualification."""
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import traceback

import numpy as np
import torch

from common import (ARMS, PLAN, SEEDS, dump, identity, initial, manifest, npz, options,
                    read_training, require, runtime, tensor_data, verify)


def parameter_identity(model):
    return {name: hashlib.sha256(parameter.detach().cpu().numpy().tobytes()).hexdigest()
            for name, parameter in model.named_parameters()}


def qualification_gate(args):
    receipt = json.loads(args.qualification_receipt.read_bytes())
    require(identity(args.qualification_receipt)["sha256"] == args.qualification_receipt_sha256,
            "Qualification execution receipt changed")
    require(receipt["schema"] == "hepta.joint-low-cost-training.qualification-exit.v1"
            and receipt["actual_exit_code"] == 0 and receipt["terminal_state"] == "succeeded"
            and all(receipt[k] is True for k in ("output_complete", "output_durable", "exit_confirmed"))
            and receipt["source_freeze_sha256"] == args.freeze_sha256, "Actual qualification exit did not close")
    path = args.qualification / "MANIFEST.json"
    require(identity(path)["sha256"] == receipt["qualification_manifest_sha256"], "Qualification manifest differs")
    files = json.loads(path.read_bytes())
    require(set(files) == {str(p.relative_to(args.qualification)) for p in args.qualification.rglob("*")
                           if p.is_file() and p != path}, "Incomplete qualification originals")
    for name, expected in files.items():
        member = args.qualification / name
        require(member.resolve().is_relative_to(args.qualification.resolve()) and identity(member) == expected,
                "Changed qualification member")
    result = json.loads((args.qualification / "RESULT.json").read_bytes())
    require(result["schema"] == "hepta.joint-low-cost-training.qualification.v1"
            and result["passed"] is True and result["exit_code"] == 0 and result["optimizer_updates"] == 0
            and result["plan"] == PLAN and result["completed_seeds"] == list(SEEDS)
            and result["identity_before"] == result["identity_after"] == verify(args), "Wrong scientific qualification")
    return receipt


def check_outcome(outcome):
    require(all(bool(torch.isfinite(v).all()) for v in outcome.values()), "Nonfinite training outcome")
    require(bool((outcome["quality"] >= -2e-13).all()) and bool((outcome["quality"] <= 1 + 2e-13).all())
            and bool((outcome["macs"] <= 18000).all()), "Invalid terminal utility or resource support")
    if "mass" in outcome:
        require(bool((outcome["mass"] >= 0).all())
                and bool((outcome["mass"].sum(-1) - 1).abs().le(PLAN["mass_sum_atol"]).all()),
                "Training terminal law is not normalized")


def _training_loss(outcome, objective_mode):
    if objective_mode == "mean_utility":
        return -outcome["utility"].mean()
    if objective_mode == "root_moment_eta5":
        moment = outcome["root_moment_eta5"]
        require(moment.ndim == 1 and moment.shape == outcome["utility"].shape and moment.numel() > 0
                and bool(torch.isfinite(moment).all()) and bool((moment > 0).all()),
                "Invalid root_moment_eta5 batch")
        return moment.mean()
    raise ValueError("Unknown training objective mode")


@torch.no_grad()
def score_training(model, data, static, deadline, *, objective_mode="mean_utility"):
    collected = {name: [] for name in ("utility", "quality", "macs", "route_mass")}
    if objective_mode == "root_moment_eta5":
        collected["root_moment_eta5"] = []
    for offset in range(0, len(data["id"]), 64):
        require(time.monotonic() < deadline, "Deadline before training-set scoring batch")
        outcome = model.objective(*tensor_data(data, slice(offset, offset + 64)), static=static,
                                  objective_mode=objective_mode)
        check_outcome(outcome)
        if static:
            route = outcome["utility"].new_zeros((len(outcome["utility"]), 5)); route[:, 1] = 1
            outcome["route_mass"] = route
        for name in collected:
            collected[name].append(outcome[name].cpu().numpy())
    arrays = {name: np.concatenate(parts) for name, parts in collected.items()}
    summary = {name: float(arrays[name].mean()) for name in ("utility", "quality", "macs")}
    summary["route_probability"] = arrays["route_mass"].mean(0).tolist()
    if objective_mode == "root_moment_eta5":
        summary["root_moment_eta5"] = float(arrays["root_moment_eta5"].mean())
    return dict(id=data["id"], **arrays), summary


def fit(args, seed, arm, data, batches, deadline, *, objective_mode="mean_utility"):
    require(objective_mode in ("mean_utility", "root_moment_eta5"), "Unknown training objective mode")
    require(objective_mode != "root_moment_eta5" or arm != "static_T",
            "root_moment_eta5 requires the stochastic 320-leaf dynamic tree")
    output = args.output / f"{seed}_{arm}"
    output.mkdir()
    model, inventory = initial(args.inputs, seed)
    model.set_arm(arm)
    before = parameter_identity(model)
    fixed = {name: digest for name, digest in before.items() if not dict(model.named_parameters())[name].requires_grad}
    buffers = {name: value.detach().clone() for name, value in model.named_buffers()}
    groups = []
    for parameters, rate in ((list(model.theta.values()), PLAN["theta_learning_rate"]),
                             ([model.alpha, model.beta], PLAN["phi_learning_rate"])):
        active = [parameter for parameter in parameters if parameter.requires_grad]
        if active:
            groups.append(dict(params=active, lr=rate))
    optimizer = torch.optim.Adam(groups, betas=tuple(PLAN["adam_betas"]), eps=PLAN["adam_epsilon"],
                                 weight_decay=0, foreach=False, fused=False, amsgrad=False)
    info = dict(seed=seed, arm=arm, initial_arrays_decoded=inventory, parameter_before=before,
                trainable_parameters={name: int(p.numel()) for name, p in model.named_parameters() if p.requires_grad},
                completed_updates=0, optimizer_state_reinitialized=True)
    if objective_mode == "root_moment_eta5":
        info.update(training_objective="root_moment_eta5", eta=5,
                    loss_reduction="mean_per_context_joint_moment",
                    numeric_scope="continuous_F64_surrogate_not_physical_qplus")
    generator, actor = model.exported()
    npz(output / "initial_generator.npz", generator); npz(output / "initial_actor.npz", actor)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    before_values, info["initial_training"] = score_training(model, data, arm == "static_T", deadline,
        objective_mode=objective_mode)
    npz(output / "initial_training.npz", before_values)
    dump(output / "START.json", info)
    with (output / "updates.jsonl").open("x", encoding="utf-8") as journal, (output / "attempts.jsonl").open("x", encoding="utf-8") as attempts:
        def attempt(event, step):
            attempts.write(json.dumps(dict(event=event, seed=seed, arm=arm, step=step)) + "\n")
            attempts.flush(); os.fsync(attempts.fileno())
        for step, indices in enumerate(batches, 1):
            require(time.monotonic() < deadline, "Deadline before optimizer update")
            wall, cpu = time.monotonic(), time.process_time()
            attempt("update_started", step)
            optimizer.zero_grad(set_to_none=True)
            outcome = model.objective(*tensor_data(data, indices), static=arm == "static_T",
                                      objective_mode=objective_mode)
            check_outcome(outcome)
            loss = _training_loss(outcome, objective_mode)
            loss.backward()
            squared = 0.0
            for name, parameter in model.named_parameters():
                if parameter.requires_grad:
                    if parameter.grad is None or not bool(torch.isfinite(parameter.grad).all()):
                        npz(output / "failed_gradients.npz", {n: p.grad.detach().cpu().numpy().copy()
                            for n, p in model.named_parameters() if p.grad is not None})
                        dump(output / "FAILED_STEP.json", dict(step=step, stage="gradient", parameter=name,
                            optimizer_entered=False, completed_updates=info["completed_updates"]))
                        raise FloatingPointError("Missing or nonfinite gradient: " + name)
                    squared += float(parameter.grad.square().sum())
                else:
                    require(parameter.grad is None, "Frozen parameter acquired a gradient")
            row = dict(seed=seed, arm=arm, step=step,
                batch_indices_sha256=hashlib.sha256(indices.tobytes()).hexdigest(),
                before={name: float(outcome[name].detach().mean()) for name in ("utility", "quality", "macs")},
                loss_gradient_norm=math.sqrt(squared))
            if objective_mode == "root_moment_eta5":
                row["before"]["root_moment_eta5"] = float(outcome["root_moment_eta5"].detach().mean())
                row["training_loss"] = float(loss.detach())
            require(math.isfinite(squared), "Gradient norm overflow before optimizer")
            attempt("optimizer_entered", step)
            try:
                optimizer.step()
                require(all(bool(torch.isfinite(p).all()) for p in model.parameters()), "Nonfinite updated parameter")
            except BaseException:
                failed_generator, failed_actor = model.exported()
                npz(output / "failed_generator.npz", failed_generator); npz(output / "failed_actor.npz", failed_actor)
                dump(output / "FAILED_STEP.json", dict(step=step, stage="optimizer_or_parameter_validation",
                    optimizer_entered=True, completed_updates=info["completed_updates"], failure=traceback.format_exc()))
                raise
            info["completed_updates"] = step
            row.update(parameter_after=parameter_identity(model), wall_seconds=time.monotonic()-wall,
                       cpu_seconds=time.process_time()-cpu)
            journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            journal.flush(); os.fsync(journal.fileno())
            attempt("update_completed_and_logged", step)
    require(info["completed_updates"] == PLAN["steps"], "Incomplete fit")
    after = parameter_identity(model)
    require(all(after[name] == digest for name, digest in fixed.items()), "A frozen parameter changed")
    require(all(torch.equal(dict(model.named_buffers())[name], value) for name, value in buffers.items()),
            "Fixed normalizer or route costs changed")
    generator, actor = model.exported()
    npz(output / "generator.npz", generator); npz(output / "actor.npz", actor)
    state = {}
    for name, parameter in model.named_parameters():
        for state_name, value in optimizer.state.get(parameter, {}).items():
            state[name + "/" + state_name] = value.detach().cpu().numpy().copy() if torch.is_tensor(value) else np.asarray(value)
    npz(output / "optimizer.npz", state)
    values, info["final_training"] = score_training(model, data, arm == "static_T", deadline,
        objective_mode=objective_mode)
    npz(output / "final_training.npz", values)
    info.update(parameter_after=after, changed_parameters=[name for name in before if before[name] != after[name]],
        fixed_parameters_unchanged=True, buffers_unchanged=True, wall_seconds=time.monotonic()-start_wall,
        cpu_seconds=time.process_time()-start_cpu, measured_scope="initial scoring, updates, saves and final scoring; setup excluded",
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        peak_rss_scope="cumulative process peak, not a per-fit isolated memory measurement")
    dump(output / "RESULT.json", info)
    manifest(output)
    return info


def main():
    parser = options(__doc__)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--qualification-receipt", type=Path, required=True)
    parser.add_argument("--qualification-receipt-sha256", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, code = time.monotonic(), 1
    record = dict(schema="hepta.joint-low-cost-training.training.v1", publication=args.publication,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), plan=PLAN,
        attempted=[], completed=[], runs={}, evaluation_inputs_read=False, evaluation_targets_read=False,
        automatic_retry=False, checkpoint_selection="final fixed update 600; no selection")
    sequence = [(seed, arm) for seed in SEEDS for arm in ARMS]
    try:
        record["identity_before"] = verify(args)
        record["qualification_execution"] = qualification_gate(args)
        record["runtime"] = runtime()
        data = read_training(args.inputs)
        dump(args.output / "START.json", record)
        deadline = started + PLAN["total_training_deadline_seconds"]
        for seed in SEEDS:
            batches = np.random.default_rng(seed + PLAN["batch_seed_offset"]).integers(1078, size=(600, 64))
            npz(args.output / f"{seed}_batches.npz", dict(indices=batches, train_ids=data["id"]))
            for arm in ARMS:
                record["attempted"].append([seed, arm])
                record["runs"][f"{seed}_{arm}"] = fit(args, seed, arm, data, batches, deadline)
                record["completed"].append([seed, arm])
                print(json.dumps(dict(seed=seed, arm=arm, completed_updates=600,
                    final_training=record["runs"][f"{seed}_{arm}"]["final_training"])), flush=True)
        require(record["completed"] == [list(v) for v in sequence], "Incomplete fixed fit inventory")
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], flush=True)
    try:
        record["identity_after"] = verify(args)
        require(record["identity_before"] == record["identity_after"] and qualification_gate(args) == record["qualification_execution"],
                "Training source, input or prior qualification changed")
    except BaseException:
        code = 1
        record["identity_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic()-started,
        completed_optimizer_updates=sum(row["completed_updates"] for row in record["runs"].values()),
        update_count_scope="closed completed fits; partial first failure retained in its update log",
        not_started=[list(v) for v in sequence if list(v) not in record["attempted"]],
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / "RESULT.json", record); manifest(args.output)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_fits=len(record["completed"]),
                         completed_optimizer_updates=record["completed_optimizer_updates"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
