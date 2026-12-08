"""Complete fifteen-mask updates for separately declared generator objectives.

All five arms retain the sampled core graph and use a single generator-only
Adam step. The history commits only after the entire paired mask population
and optimizer step succeed. This offline worker does not measure delivery NDU.
"""

import copy
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
import torch

from .conditional_mechanism_v4 import array_identity, source, tensor_task
from .contract import digest
from .kernel_control_variate_v4 import fixed_schedule_kernel_control_variate
from .model import supervised_loss, tensor_digest
from .observable_likelihood_torch_v3 import fixed_schedule_particle_likelihood
from .proper_fitting_plan_v4 import ARMS, COORDINATES, SUBSETS, identity, training_cases
from .sampled_execution_contract_v3 import model_execution_snapshot
from .sampled_model_v3 import SampledJointGeneratorV3


PROFILE = "hepta.complete-conditional-generator-update.v4"
HEAD_PREFIXES = ("actor.", "critic.", "delivery_critic.")
CONSTRUCTOR_KEYS = ("width", "depth", "mode", "boundary", "observation", "controller_width", "matched_to", "token_limit")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    return sha(path)


def configure(model):
    if type(model) is not SampledJointGeneratorV3:
        raise ValueError("Use the exact qualified sampled generator")
    model.eval()
    for name, parameter in model.named_parameters():
        parameter.requires_grad_(not name.startswith(HEAD_PREFIXES))
    model_execution_snapshot(model)
    return model


def optimizer_for(model):
    validate_model(model)
    return torch.optim.Adam([p for p in model.parameters() if p.requires_grad],
                            lr=.001, betas=(.9, .999), eps=1e-8, weight_decay=0.)


def validate_model(model):
    snapshot = model_execution_snapshot(model)
    if any(row["training"] for row in snapshot["modules"].values()):
        raise ValueError("All declared modules retain evaluation-mode execution")
    if any(p.requires_grad == name.startswith(HEAD_PREFIXES) for name, p in model.named_parameters()):
        raise ValueError("Train all generator parameters and freeze all actor/critic parameters")
    return snapshot


def validate_optimizer(model, optimizer):
    if type(optimizer) is not torch.optim.Adam or len(optimizer.param_groups) != 1:
        raise ValueError("Exactly one generator-only Adam group is required")
    group = optimizer.param_groups[0]
    expected = [p for p in model.parameters() if p.requires_grad]
    if len(group["params"]) != len(expected) or any(a is not b for a, b in zip(group["params"], expected, strict=True)):
        raise ValueError("Generator optimizer membership or parameter order changed")
    if (group["lr"] != .001 or tuple(group["betas"]) != (.9, .999) or group["eps"] != 1e-8
            or group["weight_decay"] != 0. or any(group.get(k, False) is not False for k in
                ("amsgrad", "maximize", "capturable", "differentiable", "decoupled_weight_decay"))
            or group.get("foreach") is not None or group.get("fused") is not None):
        raise ValueError("Adam execution differs from the predeclared update rule")


def initial_history():
    return {"schema": PROFILE + ".history", "completed_updates": 0,
            "rows": [{"subset": m, "count": 0, "sum": 0., "mean": 0.} for m in SUBSETS]}


def validate_history(history, completed):
    if (type(history) is not dict or set(history) != {"schema", "completed_updates", "rows"}
            or history["schema"] != PROFILE + ".history" or type(completed) is not int or completed < 0
            or history["completed_updates"] != completed or len(history["rows"]) != len(SUBSETS)):
        raise ValueError("History must belong to the complete previous update prefix")
    for row, mask in zip(history["rows"], SUBSETS, strict=True):
        if (type(row) is not dict or set(row) != {"subset", "count", "sum", "mean"}
                or row["subset"] != mask or type(row["count"]) is not int or row["count"] != completed
                or type(row["sum"]) not in (int, float) or not math.isfinite(row["sum"])
                or row["mean"] != (row["sum"] / completed if completed else 0.)
                or completed == 0 and row["sum"] != 0.):
            raise ValueError("A subset history is incomplete, nonfinite or inconsistent")
    return {row["subset"]: row["mean"] for row in history["rows"]}


def completed_history(history, update, records):
    validate_history(history, update)
    if len(records) != 15 or {row["case"]["subset"] for row in records} != set(SUBSETS):
        raise ValueError("History cannot commit a partial or repeated mask population")
    values = {row["case"]["subset"]: row["objective"] for row in records}
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in values.values()):
        raise ValueError("Only finite completed scalar objectives enter the history")
    candidate = copy.deepcopy(history)
    candidate["completed_updates"] = update + 1
    for row in candidate["rows"]:
        row["sum"] = math.fsum((row["sum"], values[row["subset"]]))
        row["count"] += 1; row["mean"] = row["sum"] / row["count"]
    validate_history(candidate, update + 1)
    return candidate


def reconstruction_objective(model, public, target, case, historical_mean):
    values, scores, receipts = [], [], []
    before = digest(model_execution_snapshot(model))
    for seed in case["seeds"]:
        generator = torch.Generator(device="cpu").manual_seed(seed)
        state = model.encode(public); logs, transitions = [], []
        for action in case["schedule"]:
            state, auxiliary = model.advance(state, action, public, core_generator=generator)
            logs.append(auxiliary["kernel_log_mass"].sum()); transitions.append(auxiliary["sampled_receipt"])
        values.append(-supervised_loss(model, state, target)); scores.append(torch.stack(logs).sum())
        receipts.append({"seed": seed, "terminal_state_sha256": tensor_digest(state.tensors()),
                         "final_rng_sha256": tensor_digest(generator.get_state()), "steps": transitions})
    values, scores = torch.stack(values), torch.stack(scores)
    count = len(values)
    baseline = (values.new_full((1,), historical_mean) if count == 1 else
                torch.stack([torch.cat((values[:i], values[i + 1:])).mean() for i in range(count)]).detach())
    surrogate = (values + (values - baseline).detach() * scores).mean()
    if digest(model_execution_snapshot(model)) != before:
        raise ValueError("Model changed while constructing a reconstruction objective")
    return {"surrogate": surrogate, "objective": values.mean(), "observations": [],
            "receipt": {"profile": PROFILE + ".reconstruction", "particles": receipts,
                "negative_supervised_loss": values.detach().tolist(), "score_baselines": baseline.tolist(),
                "complete_global_H_score": True, "private_target_enters_generation_state": False}}


def objective(model, public, observation, target, case, historical_mean):
    arm = case["arm"]
    if arm.startswith("joint_bound_"):
        value = fixed_schedule_particle_likelihood(model, public, observation,
            seeds=case["seeds"], schedule=case["schedule"])
        surrogate = value["surrogate"] / COORDINATES
        if len(case["seeds"]) == 1:
            surrogate = surrogate - historical_mean * value["particle_hit_log_masses"].sum()
        return {"surrogate": surrogate, "objective": value["sample_log_mean_likelihood"] / COORDINATES,
            "observations": [], "receipt": {**value["receipt"], "normalization_coordinates": COORDINATES,
                "historical_mean_for_K1": historical_mean if len(case["seeds"]) == 1 else None,
                "normalized_particle_weights": value["normalized_particle_weights"].tolist(),
                "finite_K_strict_marginal_propriety_claimed": False}}
    if arm.startswith("reconstruction_"):
        return reconstruction_objective(model, public, target, case, historical_mean)
    if arm == "kernel_cv_k4":
        return fixed_schedule_kernel_control_variate(model, public, observation,
            core_seeds=case["seeds"], emission_seeds=case["emission_seeds"], schedule=case["schedule"])
    raise ValueError("Unknown generator objective")


def train_update(model, optimizer, history, arm, update, directory, *, qualification=False):
    """Accumulate at fixed theta, then one step and one complete history commit.

    Exceptions retain the written prefix and leave the history uncommitted.
    A failure before optimizer.step leaves parameters/optimizer unchanged;
    a failure during/after that call ends the run and retains its failed state.
    No attempt is automatically retried or reduced to successful examples.
    """
    started, cpu = time.perf_counter(), time.process_time()
    if arm not in ARMS or type(qualification) is not bool:
        raise ValueError("Unknown arm or qualification role")
    cases = training_cases(update, arm, qualification=qualification)
    means = validate_history(history, update)
    before = validate_model(model); validate_optimizer(model, optimizer)
    root = Path(directory); root.mkdir(parents=True, exist_ok=False)
    plan = {"profile": PROFILE, "arm": arm, "update": update, "qualification": qualification,
            "cases": cases, "history_before": history, "model_before": before,
            "optimizer_before_sha256": tensor_digest(optimizer.state_dict())}
    write_json(root / "PLAN.json", plan)
    observation, source_receipt = source(cases[0]["source_id"], cases[0]["namespace"])
    write_json(root / "SOURCE.json", source_receipt)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **observation)
    frozen_heads = tensor_digest({n: p for n, p in model.named_parameters() if n.startswith(HEAD_PREFIXES)})
    optimizer.zero_grad(set_to_none=True)
    records = []
    for position, case in enumerate(cases):
        public, target = tensor_task(observation, case["subset"])
        estimate = objective(model, public, observation, target, case, means[case["subset"]])
        score, surrogate = estimate["objective"], estimate["surrogate"]
        if any(value.ndim or not bool(torch.isfinite(value)) for value in (score, surrogate)):
            raise ArithmeticError("Nonfinite conditional objective; stop the entire run")
        # The history is a frozen number from earlier completed updates. No
        # target/gradient from this batch updates it while theta is fixed.
        (-surrogate / len(cases)).backward()
        arrays = {f"p{i}_{name}": value for i, obs in enumerate(estimate.get("observations", [])) for name, value in obs.items()}
        particle_file = None
        if arrays:
            path = root / f"PARTICLES-{position:02d}.npz"
            with path.open("xb") as stream:
                np.savez_compressed(stream, **arrays)
            particle_file = {"path": path.name, "sha256": sha(path), "bytes": path.stat().st_size,
                             "canonical_bundles": len(estimate["observations"])}
        row = {"case": case, "case_id": identity(case), "objective": float(score.detach()),
               "baseline_from_prior_completed_updates": means[case["subset"]],
               "public_sha256": tensor_digest(public), "target_sha256": array_identity(observation),
               "particle_file": particle_file, "objective_receipt": estimate["receipt"]}
        write_json(root / f"CASE-{position:02d}.json", row); records.append(row)
    candidate_history = completed_history(history, update, records)
    if digest(validate_model(model)) != digest(before):
        raise ValueError("Parameters/flags changed before the complete batch optimizer step")
    named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
    gradients, absent = {}, []
    for name, parameter in named:
        if parameter.grad is None:
            parameter.grad = torch.zeros_like(parameter); absent.append(name)
        if not bool(torch.isfinite(parameter.grad).all()):
            raise ArithmeticError("Nonfinite complete-batch gradient; do not clip or step")
        gradients[name] = parameter.grad
    raw_digest = tensor_digest(gradients)
    raw_norm = torch.nn.utils.clip_grad_norm_([p for _, p in named], 5., error_if_nonfinite=True)
    clipped_digest = tensor_digest(gradients)
    optimizer.step()
    after = validate_model(model)
    if tensor_digest({n: p for n, p in model.named_parameters() if n.startswith(HEAD_PREFIXES)}) != frozen_heads:
        raise ArithmeticError("Frozen actor/critic parameters changed")
    for state in optimizer.state.values():
        if any(torch.is_tensor(value) and not bool(torch.isfinite(value).all()) for value in state.values()):
            raise ArithmeticError("Nonfinite post-step optimizer state; retain failed run")
    history.clear(); history.update(candidate_history)
    result = {"schema": PROFILE, "arm": arm, "update": update, "completed_masks": len(records),
        "actual_latent_particle_paths": sum(len(row["case"]["seeds"]) for row in records),
        "canonical_particle_bundles_retained": sum(0 if row["particle_file"] is None else row["particle_file"]["canonical_bundles"] for row in records),
        "mean_objective": math.fsum(row["objective"] for row in records) / len(records),
        "gradient_before_clip_sha256": raw_digest, "gradient_after_clip_sha256": clipped_digest,
        "gradient_preclip_l2": float(raw_norm), "torch_clip_scale": min(1., 5. / (float(raw_norm) + 1e-6)),
        "clipping_bias_explicit": True, "absent_trainable_gradients_written_as_zero": absent,
        "model_after_sha256": digest(after), "optimizer_after_sha256": tensor_digest(optimizer.state_dict()),
        "history_after": copy.deepcopy(history), "history_commit_after_complete_batch_and_step": True,
        "actor_and_critics_unchanged": True, "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "deployed_NDU_or_actual_delivery_cost_claimed": False}
    write_json(root / "UPDATE.json", result)
    return result


def checkpoint(model, optimizer, history, arm, completed, path, *, bindings):
    validate_history(history, completed); validate_optimizer(model, optimizer)
    snapshot = validate_model(model)
    if arm not in ARMS or type(bindings) is not dict or not bindings:
        raise ValueError("Checkpoint requires its explicit arm and source/protocol binding")
    payload = {"schema": PROFILE + ".checkpoint", "arm": arm, "completed_updates": completed,
        "model": model.state_dict(), "buffers": {n: b.detach().clone() for n, b in model.named_buffers()},
        "execution": snapshot, "optimizer": optimizer.state_dict(), "history": copy.deepcopy(history),
        "bindings": copy.deepcopy(bindings), "randomness": "all_core_and_emission_streams_owned_by_predeclared_case_seed; no_persistent_training_RNG"}
    with Path(path).open("xb") as stream:
        torch.save(payload, stream)
    receipt = {"schema": PROFILE + ".checkpoint-receipt", "file_sha256": sha(path),
        "payload_sha256": tensor_digest(payload), "bytes": Path(path).stat().st_size,
        "model_execution_sha256": digest(snapshot), "completed_updates": completed,
        "arm": arm, "bindings": bindings, "optimizer_and_history_retained": True}
    write_json(str(path) + ".json", receipt)
    return receipt


def restore(path, receipt, *, bindings):
    if (receipt.get("schema") != PROFILE + ".checkpoint-receipt" or Path(path).stat().st_size != receipt.get("bytes")
            or sha(path) != receipt["file_sha256"] or receipt["bindings"] != bindings):
        raise ValueError("Checkpoint bytes or independent source/protocol binding changed")
    payload = torch.load(path, map_location="cpu", weights_only=True)
    if (payload["schema"] != PROFILE + ".checkpoint" or tensor_digest(payload) != receipt["payload_sha256"]
            or payload["bindings"] != bindings or payload["arm"] != receipt["arm"]
            or payload["completed_updates"] != receipt["completed_updates"]):
        raise ValueError("Complete training checkpoint identity changed")
    config = payload["execution"]["config"]
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = SampledJointGeneratorV3(**{k: config[k] for k in CONSTRUCTOR_KEYS})
    model.load_state_dict(payload["model"], strict=True); configure(model)
    actual_buffers = dict(model.named_buffers())
    if set(actual_buffers) != set(payload["buffers"]):
        raise ValueError("Nonpersistent or persistent buffer population changed")
    with torch.no_grad():
        for name, value in payload["buffers"].items():
            if actual_buffers[name].shape != value.shape or actual_buffers[name].dtype != value.dtype:
                raise ValueError("Checkpoint buffer layout changed")
            actual_buffers[name].copy_(value)
    if validate_model(model) != payload["execution"] or digest(payload["execution"]) != receipt["model_execution_sha256"]:
        raise ValueError("Restored execution environment, model flags or parameters differ")
    optimizer = optimizer_for(model); optimizer.load_state_dict(payload["optimizer"])
    validate_optimizer(model, optimizer)
    if tensor_digest(optimizer.state_dict()) != tensor_digest(payload["optimizer"]):
        raise ValueError("Restored Adam state changed")
    history = copy.deepcopy(payload["history"]); validate_history(history, payload["completed_updates"])
    return model, optimizer, history
