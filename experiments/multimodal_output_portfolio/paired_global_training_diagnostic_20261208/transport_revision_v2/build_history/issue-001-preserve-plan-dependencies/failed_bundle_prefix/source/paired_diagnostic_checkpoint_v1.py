"""Complete scientific checkpoints for the independent 18-update diagnostic.

All parameter/buffer bytes, execution flags, Adam moments/steps, completed
history and the next counter-derived owned-stream identity are retained.
Process-global Torch RNG is never a training stream and is not silently
substituted for the recorded stateless data/core/emission schedule.
"""

import copy
import math
import os
from pathlib import Path

import torch

import paired_global_objective_v1 as q
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import (
    CONSTRUCTOR_KEYS, configure, optimizer_for, validate_optimizer,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_model_v3 import SampledJointGeneratorV3
from paired_diagnostic_contract_v1 import (
    ARMS, PROFILE, fsync_directory, identity, require, sha, write_json,
)


def logical_randomness(binding, completed):
    return {"profile": q.STREAM_PROFILE, "study_seed": binding["study_seed"], "next_counter": completed,
        "next_update_roles": ["BASELINE"] if binding["arm"] == "proper_k8_r2" else ["D", "NORMALIZER"],
        "data_and_generation_streams_owned_by_frozen_seed_identity": True,
        "persistent_training_RNG_exists": False, "global_Torch_RNG_used_for_training": False,
        "target_source_case_model_and_score_excluded_from_generation_seed": True}


def validate_history(history, completed, arm, names):
    require(type(completed) is int and 0 <= completed <= 3 and type(history) is list and len(history) == completed,
            "Checkpoint history does not contain exactly the completed update prefix")
    for i, row in enumerate(history):
        used = row["used_parameters"]
        require(row["step"] == i+1 and row["counter"] == i and row["arm"] == arm
                and type(used) is list and len(used) == len(set(used)) and set(used) <= set(names)
                and row["optimizer_step_returned"] is True and row["optimizer_updates"] == 1,
                "A checkpoint contains a partial, duplicated or substituted update")
        coefficient = row["used_coefficient"]
        current = row["current_A12"]
        require(type(coefficient) in (float, int) and math.isfinite(coefficient) and 1 <= coefficient <= 4,
                "Invalid committed optimizer coefficient")
        if arm == "proper_k8_r2":
            require(coefficient == 1 and current is None, "Baseline acquired a hidden harmonic multiplier")
        else:
            require(type(current) is float and math.isfinite(current) and 1 <= current <= 4,
                    "Missing complete independent normalizer coefficient")
            expected = current if arm == "fresh_harmonic" else (1. if i == 0 else history[i-1]["current_A12"])
            require(coefficient == expected, "Predictable/current coefficient chronology changed")
    return {name: sum(name in row["used_parameters"] for row in history) for name in names}


def validate_state(model, optimizer, history, completed, binding):
    require(binding["profile"] == PROFILE and binding["arm"] in ARMS, "Wrong diagnostic checkpoint profile")
    execution = q.validate_model(model); validate_optimizer(model, optimizer)
    require(all(p.grad is None for p in model.parameters()), "Checkpoint must preserve actual None accumulated gradients")
    require(all(bool(torch.isfinite(t).all()) for t in [*model.parameters(), *model.buffers()]),
            "Nonfinite model or buffer in complete checkpoint")
    named = [(name, parameter) for name, parameter in model.named_parameters() if parameter.requires_grad]
    counts = validate_history(history, completed, binding["arm"], [name for name, _ in named])
    require(set(optimizer.state) <= {p for _, p in named}, "Adam contains an undeclared or frozen parameter")
    for name, parameter in named:
        state = optimizer.state.get(parameter)
        if counts[name] == 0:
            require(state is None, "Adam state exists for a parameter whose gradients were always None")
            continue
        require(type(state) is dict and set(state) == {"step", "exp_avg", "exp_avg_sq"}, "Incomplete Adam parameter state")
        step = state["step"]
        require(torch.is_tensor(step) and step.device.type == "cpu" and step.numel() == 1
                and bool(torch.isfinite(step).all()) and float(step.item()) == counts[name],
                "Adam step counter differs from actual non-None gradient history")
        for field in ("exp_avg", "exp_avg_sq"):
            value = state[field]
            require(torch.is_tensor(value) and value.shape == parameter.shape and value.dtype == parameter.dtype
                    and value.device.type == "cpu" and not value.requires_grad and bool(torch.isfinite(value).all()),
                    "Adam moment layout or numeric domain changed")
        require(bool((state["exp_avg_sq"] >= 0).all()), "Negative Adam second moment")
    return execution


def numerical_identity(model, optimizer):
    """Exact scientific initialization comparison, excluding arm/transport IDs."""
    return q.tensor_digest({"model": model.state_dict(), "buffers": dict(model.named_buffers()),
        "execution": q.validate_model(model), "optimizer": optimizer.state_dict()})


def durable_packet(path, payload):
    with Path(path).open("xb") as stream:
        torch.save(payload, stream); stream.flush(); os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)
    return {"file_sha256": sha(path), "bytes": Path(path).stat().st_size, "payload_sha256": q.tensor_digest(payload)}


def save_checkpoint(model, optimizer, history, binding, completed, initial_identity, parent, path):
    execution = validate_state(model, optimizer, history, completed, binding)
    require((completed == 0 and parent is None) or (completed > 0 and type(parent) is dict),
            "Complete checkpoint ancestry is missing")
    payload = {"schema": PROFILE + ".checkpoint", "bindings": copy.deepcopy(binding),
        "completed_updates": completed, "history": copy.deepcopy(history), "initial_numerical_sha256": initial_identity,
        "model": model.state_dict(), "buffers": {n: b.detach().clone() for n, b in model.named_buffers()},
        "execution": execution, "optimizer": optimizer.state_dict(),
        "logical_randomness": logical_randomness(binding, completed), "parent": copy.deepcopy(parent),
        "last_A12": None if binding["arm"] == "proper_k8_r2" else (1. if completed == 0 else history[-1]["current_A12"])}
    packet = durable_packet(path, payload)
    receipt = {"schema": PROFILE + ".checkpoint-receipt", **packet, "bindings": binding,
        "completed_updates": completed, "initial_numerical_sha256": initial_identity,
        "numerical_state_sha256": numerical_identity(model, optimizer), "execution_sha256": identity(execution),
        "history_sha256": identity(history), "logical_randomness_sha256": identity(payload["logical_randomness"]),
        "last_A12": payload["last_A12"], "parent": parent, "all_accumulated_gradients_None": True,
        "model_buffers_flags_Adam_history_and_next_stream_counter_retained": True}
    write_json(str(path) + ".json", receipt)
    return receipt


def restore_checkpoint(path, receipt, *, binding, completed):
    require(receipt["schema"] == PROFILE + ".checkpoint-receipt" and receipt["bindings"] == binding
            and receipt["completed_updates"] == completed and Path(path).stat().st_size == receipt["bytes"]
            and sha(path) == receipt["file_sha256"], "A complete original checkpoint identity changed")
    payload = torch.load(path, map_location="cpu", weights_only=True)
    require(payload["schema"] == PROFILE + ".checkpoint" and payload["bindings"] == binding
            and payload["completed_updates"] == completed and q.tensor_digest(payload) == receipt["payload_sha256"]
            and payload["initial_numerical_sha256"] == receipt["initial_numerical_sha256"]
            and payload["parent"] == receipt["parent"] and payload["last_A12"] == receipt["last_A12"]
            and payload["logical_randomness"] == logical_randomness(binding, completed)
            and identity(payload["logical_randomness"]) == receipt["logical_randomness_sha256"]
            and identity(payload["history"]) == receipt["history_sha256"],
            "Checkpoint model/history/next-owned-stream binding differs")
    global_rng = torch.get_rng_state().clone()
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = SampledJointGeneratorV3(**{k: payload["execution"]["config"][k] for k in CONSTRUCTOR_KEYS})
    model.load_state_dict(payload["model"], strict=True); configure(model)
    buffers = dict(model.named_buffers())
    require(set(buffers) == set(payload["buffers"]), "Persistent or nonpersistent buffer population changed")
    with torch.no_grad():
        for name, value in payload["buffers"].items():
            require(buffers[name].shape == value.shape and buffers[name].dtype == value.dtype, "Changed buffer layout")
            buffers[name].copy_(value)
    optimizer = optimizer_for(model); optimizer.load_state_dict(payload["optimizer"])
    history = copy.deepcopy(payload["history"])
    execution = validate_state(model, optimizer, history, completed, binding)
    require(execution == payload["execution"] and identity(execution) == receipt["execution_sha256"]
            and numerical_identity(model, optimizer) == receipt["numerical_state_sha256"]
            and q.tensor_digest(optimizer.state_dict()) == q.tensor_digest(payload["optimizer"]),
            "Cold restoration changed exact model, execution flags or Adam state")
    expected_last = None if binding["arm"] == "proper_k8_r2" else (1. if completed == 0 else history[-1]["current_A12"])
    require(payload["last_A12"] == expected_last and torch.equal(global_rng, torch.get_rng_state()),
            "Cold restoration changed coefficient chronology or polluted process-global RNG")
    return model, optimizer, history, payload["initial_numerical_sha256"]
