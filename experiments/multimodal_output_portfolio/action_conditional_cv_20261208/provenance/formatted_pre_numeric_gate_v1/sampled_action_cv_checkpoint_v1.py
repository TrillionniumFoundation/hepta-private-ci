"""Safe complete checkpoints for model, auxiliary critic and both Adam states.

These are complete committed boundaries, not authority to retry an unknown
request. The first study executes whole runs; any future continuation owner
must also prove the complete prior request prefix and one canonical claim.
"""

import copy
import hashlib
from pathlib import Path

import torch

from .contract import digest
from .model import tensor_digest
from .sampled_action_cv_execution_v1 import model_execution_snapshot
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_update_v3 import frozen_digest


SCHEMA = "hepta.action-cv-complete-training-checkpoint.v1"


def _inventory(module):
    return {
        name: {
            "shape": list(parameter.shape),
            "dtype": str(parameter.dtype),
            "device": str(parameter.device),
            "requires_grad": parameter.requires_grad,
        }
        for name, parameter in module.named_parameters()
    }


def _modes(module):
    return {name: submodule.training for name, submodule in module.named_modules()}


def _optimizer_layout(optimizer, module):
    names = {id(parameter): name for name, parameter in module.named_parameters()}
    return [
        {
            key: [names[id(parameter)] for parameter in value]
            if key == "params"
            else value
            for key, value in group.items()
        }
        for group in optimizer.param_groups
    ]


def _validate_progress(history, progress, completed):
    state = history.state()
    if (
        type(completed) is not int
        or completed < 0
        or history._active is not None
        or state["completed_updates"] != completed
        or state["completed_episodes"] != 5 * completed
        or state["strength"] != 1.0
        or set(progress)
        != {
            "completed_batches",
            "optimizer_steps",
            "supervised_nodes",
            "history_sha256",
        }
        or any(
            type(progress[key]) is not int or progress[key] < 0
            for key in ("completed_batches", "optimizer_steps", "supervised_nodes")
        )
        or progress["completed_batches"] != completed
        or progress["optimizer_steps"] > completed
        or not 0 <= progress["supervised_nodes"] <= completed * 5 * 3
        or type(progress["history_sha256"]) is not str
        or len(progress["history_sha256"]) != 64
        or not set(progress["history_sha256"]) <= set("0123456789abcdef")
    ):
        raise ValueError(
            "Only a complete jointly committed model/history/critic boundary can be saved"
        )


def checkpoint(
    directory,
    model,
    optimizer,
    critic,
    critic_optimizer,
    progress,
    history,
    completed,
    binding,
    prefix,
    *,
    exported,
    previous=None,
):
    _validate_progress(history, progress, completed)
    if len(prefix) != completed or [row["update"] for row in prefix] != list(
        range(completed)
    ):
        raise ValueError(
            "Checkpoint requires the complete ordered committed update prefix"
        )
    payload = {
        "schema": SCHEMA,
        "binding": copy.deepcopy(binding),
        "config": copy.deepcopy(model.config),
        "critic_config": copy.deepcopy(critic.config),
        "completed_updates": completed,
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "critic": critic.state_dict(),
        "critic_optimizer": critic_optimizer.state_dict(),
        "critic_progress": copy.deepcopy(progress),
        "history": history.state(),
        "torch_rng_state": torch.get_rng_state(),
        "model_parameter_inventory": _inventory(model),
        "critic_parameter_inventory": _inventory(critic),
        "model_modes": _modes(model),
        "critic_modes": _modes(critic),
        "model_optimizer_layout": _optimizer_layout(optimizer, model),
        "critic_optimizer_layout": _optimizer_layout(critic_optimizer, critic),
        "frozen_model_critics_sha256": frozen_digest(model),
        "execution_snapshot": model_execution_snapshot(model),
        "complete_update_prefix": copy.deepcopy(prefix),
        "complete_update_prefix_sha256": digest(prefix),
    }
    for name in ("model", "optimizer", "critic", "critic_optimizer", "torch_rng_state"):
        payload[name + "_sha256"] = tensor_digest(payload[name])
    payload["critic_progress_sha256"] = digest(progress)
    name = ("CHECKPOINT" if exported else "RECOVERY") + f"-{completed:04d}.pt"
    directory = Path(directory)
    pin = save_torch(directory / name, payload)
    receipt = {
        "schema": SCHEMA,
        "path": name,
        "sha256": pin,
        "binding": copy.deepcopy(binding),
        "completed_updates": completed,
        "exported": exported,
        "history": history.state(),
        "critic_progress": copy.deepcopy(progress),
        "complete_update_prefix_sha256": payload["complete_update_prefix_sha256"],
        **{key: value for key, value in payload.items() if key.endswith("_sha256")},
    }
    write_json(directory / (name + ".json"), receipt)
    write_json(
        directory / "LATEST.json", receipt, replace=(directory / "LATEST.json").exists()
    )
    if previous and not previous["exported"]:
        # This worker's superseded recovery tensor only; its small receipt and
        # all original request evidence remain. Never delete an old study file.
        (directory / previous["path"]).unlink()
    return receipt


def restore_checkpoint(
    path,
    expected_sha256,
    model,
    optimizer,
    critic,
    critic_optimizer,
    history,
    binding,
    expected_prefix,
):
    path = Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("Checkpoint bytes changed")
    value = torch.load(path, map_location="cpu", weights_only=True)
    if (
        value.get("schema") != SCHEMA
        or value["binding"] != binding
        or value["config"] != model.config
        or value["critic_config"] != critic.config
        or value["model_parameter_inventory"] != _inventory(model)
        or value["critic_parameter_inventory"] != _inventory(critic)
        or value["model_modes"] != _modes(model)
        or value["critic_modes"] != _modes(critic)
        or value["model_optimizer_layout"] != _optimizer_layout(optimizer, model)
        or value["critic_optimizer_layout"]
        != _optimizer_layout(critic_optimizer, critic)
        or value["complete_update_prefix"] != expected_prefix
        or value["complete_update_prefix_sha256"] != digest(expected_prefix)
        or value["critic_progress_sha256"] != digest(value["critic_progress"])
    ):
        raise ValueError(
            "Complete checkpoint source/runtime/run/prefix/model/optimizer binding differs"
        )
    for name in ("model", "optimizer", "critic", "critic_optimizer", "torch_rng_state"):
        if tensor_digest(value[name]) != value[name + "_sha256"]:
            raise ValueError("A checkpoint tensor tree differs: " + name)
    model.load_state_dict(value["model"], strict=True)
    critic.load_state_dict(value["critic"], strict=True)
    optimizer.load_state_dict(value["optimizer"])
    critic_optimizer.load_state_dict(value["critic_optimizer"])
    for name, restored in (
        ("model", model.state_dict()),
        ("optimizer", optimizer.state_dict()),
        ("critic", critic.state_dict()),
        ("critic_optimizer", critic_optimizer.state_dict()),
    ):
        if tensor_digest(restored) != value[name + "_sha256"]:
            raise ValueError("Strict restored tensor state differs: " + name)
    if any(
        not bool(torch.isfinite(parameter).all())
        for module in (model, critic)
        for parameter in module.parameters()
    ):
        raise ValueError("A restored parameter is nonfinite")
    if frozen_digest(model) != value["frozen_model_critics_sha256"]:
        raise ValueError("Original frozen model critics differ")
    state = value["history"]
    if history._active is not None or history.strength != state["strength"]:
        raise ValueError("Cannot restore an open or different baseline")
    history.updates = state["completed_updates"]
    history.episodes = state["completed_episodes"]
    history.total = state["residual_sum"]
    if history.state() != state:
        raise ValueError("Full historical baseline restoration differs")
    progress = copy.deepcopy(value["critic_progress"])
    _validate_progress(history, progress, value["completed_updates"])
    torch.set_rng_state(value["torch_rng_state"])
    if tensor_digest(torch.get_rng_state()) != value["torch_rng_state_sha256"]:
        raise ValueError("Global Torch RNG restoration differs")
    if model_execution_snapshot(model) != value["execution_snapshot"]:
        raise ValueError("Restored closed execution snapshot differs")
    return value["completed_updates"], progress
