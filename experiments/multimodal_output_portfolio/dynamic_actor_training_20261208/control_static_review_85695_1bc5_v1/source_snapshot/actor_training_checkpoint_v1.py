"""Exact complete actor-SGD state, including the deliberately empty moment state."""
import copy
import os
from pathlib import Path

import torch

import actor_training_contract_v1 as c
import dynamic_pair_actor_root_v1 as actor
import paired_global_objective_v1 as q
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import CONSTRUCTOR_KEYS
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_model_v3 import SampledJointGeneratorV3


def optimizer_for(model):
    actor.model_identity(model)
    return torch.optim.SGD([parameter for name, parameter in model.named_parameters() if name in c.PARAMETERS],
        **{key: value for key, value in c.OPTIMIZER.items() if key not in ("type", "gradient_clipping")})


def frozen_identity(model):
    return q.tensor_digest({"parameters": {name: value for name, value in model.named_parameters()
                                           if name not in c.PARAMETERS},
                            "all_buffers": dict(model.named_buffers())})


def numerical_identity(model, optimizer):
    return q.tensor_digest({"model": model.state_dict(), "all_buffers": dict(model.named_buffers()),
                            "execution": actor.model_identity(model), "optimizer": optimizer.state_dict()})


def validate_state(model, optimizer, history, completed, binding):
    c.require(binding == c.binding(binding["ancestor"], binding["arm"],
                protocol_sha256=binding["protocol_sha256"], source_manifest_sha256=binding["source_manifest_sha256"]),
              "Wrong training checkpoint binding")
    execution = actor.model_identity(model)
    named = [(name, value) for name, value in model.named_parameters() if name in c.PARAMETERS]
    c.require(type(optimizer) is torch.optim.SGD and len(optimizer.param_groups) == 1 and not optimizer.state,
              "Expected fixed SGD with no momentum state; no hidden adaptive optimizer")
    group = optimizer.param_groups[0]
    expected = {key: value for key, value in c.OPTIMIZER.items() if key not in ("type", "gradient_clipping")}
    c.require(set(group) == {*expected, "params"} and all(group[key] == value for key, value in expected.items())
              and len(group["params"]) == len(named)
              and all(left is right for left, (_, right) in zip(group["params"], named, strict=True)),
              "SGD execution options or exact last-layer membership changed")
    c.require(type(completed) is int and 0 <= completed <= c.STEPS and type(history) is list and len(history) == completed,
              "History is not the full committed update prefix")
    for index, row in enumerate(history):
        c.require(row["step"] == index+1 and row["arm"] == binding["arm"]
                  and row["optimizer_step_returned"] is True and row["optimizer_updates"] == 1
                  and len(row["estimator_result_sha256"]) == c.ESTIMATES_PER_STEP
                  and row["used_parameters"] == list(c.PARAMETERS), "A missing or substituted update entered history")
    return execution


def logical_randomness(binding, completed):
    return {"profile": c.STREAM_PROFILE, "ancestor": binding["ancestor"], "next_step": completed+1,
            "next_estimate_indices": list(range(c.ESTIMATES_PER_STEP)) if completed < c.STEPS else [],
            "seeds_exclude_arm_model_target_and_realized_stopping_time": True,
            "common_innovations_across_arms_are_intentional": True,
            "owned_streams_are_counter_derived_no_persistent_generator_state": True,
            "process_global_torch_rng_used_for_training": False}


def durable_packet(path, value):
    with Path(path).open("xb") as stream:
        torch.save(value, stream); stream.flush(); os.fsync(stream.fileno())
    c.fsync_directory(Path(path).parent)
    return {"file_sha256": c.sha(path), "bytes": Path(path).stat().st_size, "payload_sha256": q.tensor_digest(value)}


def save_checkpoint(model, optimizer, history, *, binding, completed, initial_identity, frozen_sha256, parent, path):
    execution = validate_state(model, optimizer, history, completed, binding)
    c.require(frozen_identity(model) == frozen_sha256, "Generator, first actor layer or buffer changed")
    c.require((completed == 0 and parent is None) or (completed > 0 and type(parent) is dict),
              "Complete original predecessor is required")
    payload = {"schema": c.PROFILE + ".checkpoint", "binding": copy.deepcopy(binding),
        "completed_updates": completed, "history": copy.deepcopy(history), "initial_numerical_sha256": initial_identity,
        "frozen_parameters_and_buffers_sha256": frozen_sha256, "parent": copy.deepcopy(parent),
        "model": model.state_dict(), "buffers": {name: value.detach().clone() for name, value in model.named_buffers()},
        "execution": execution, "optimizer": optimizer.state_dict(), "logical_randomness": logical_randomness(binding, completed)}
    packet = durable_packet(path, payload)
    receipt = {"schema": c.PROFILE + ".checkpoint-receipt", **packet, "binding": binding,
        "completed_updates": completed, "initial_numerical_sha256": initial_identity,
        "frozen_parameters_and_buffers_sha256": frozen_sha256, "parent": parent,
        "model_identity": execution,
        "numerical_state_sha256": numerical_identity(model, optimizer), "history_sha256": c.identity(history),
        "logical_randomness_sha256": c.identity(payload["logical_randomness"]),
        "SGD_momentum_state_is_empty_not_missing": True, "all_accumulated_gradients_None": True,
        "optimizer_step_counter_is_explicit_history_not_fabricated_SGD_state": True}
    c.write_json(str(path) + ".json", receipt)
    return receipt


def restore_checkpoint(path, receipt, *, binding, completed):
    c.require(receipt["schema"] == c.PROFILE + ".checkpoint-receipt" and receipt["binding"] == binding
              and receipt["completed_updates"] == completed and Path(path).stat().st_size == receipt["bytes"]
              and c.sha(path) == receipt["file_sha256"], "Original checkpoint file or chain binding differs")
    payload = torch.load(path, map_location="cpu", weights_only=True)
    c.require(payload["schema"] == c.PROFILE + ".checkpoint" and payload["binding"] == binding
              and payload["completed_updates"] == completed and q.tensor_digest(payload) == receipt["payload_sha256"]
              and payload["initial_numerical_sha256"] == receipt["initial_numerical_sha256"]
              and payload["frozen_parameters_and_buffers_sha256"] == receipt["frozen_parameters_and_buffers_sha256"]
              and payload["parent"] == receipt["parent"] and c.identity(payload["history"]) == receipt["history_sha256"]
              and payload["logical_randomness"] == logical_randomness(binding, completed)
              and c.identity(payload["logical_randomness"]) == receipt["logical_randomness_sha256"],
              "Original checkpoint payload/history/next-stream identity differs")
    global_rng = torch.get_rng_state().clone()
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = SampledJointGeneratorV3(**{key: payload["execution"]["config"][key] for key in CONSTRUCTOR_KEYS})
    model.load_state_dict(payload["model"], strict=True); actor.configure_last_layer_actor(model)
    buffers = dict(model.named_buffers())
    c.require(set(buffers) == set(payload["buffers"]), "Buffer population changed during cold restoration")
    with torch.no_grad():
        for name, value in payload["buffers"].items():
            c.require(buffers[name].shape == value.shape and buffers[name].dtype == value.dtype, "Buffer layout changed")
            buffers[name].copy_(value)
    optimizer = optimizer_for(model); optimizer.load_state_dict(payload["optimizer"])
    history = copy.deepcopy(payload["history"])
    execution = validate_state(model, optimizer, history, completed, binding)
    c.require(execution == payload["execution"] == receipt["model_identity"]
              and frozen_identity(model) == receipt["frozen_parameters_and_buffers_sha256"]
              and numerical_identity(model, optimizer) == receipt["numerical_state_sha256"]
              and q.tensor_digest(optimizer.state_dict()) == q.tensor_digest(payload["optimizer"])
              and torch.equal(global_rng, torch.get_rng_state()), "Cold restoration changed scientific state or global RNG")
    return model, optimizer, history, payload["initial_numerical_sha256"], payload["frozen_parameters_and_buffers_sha256"]
