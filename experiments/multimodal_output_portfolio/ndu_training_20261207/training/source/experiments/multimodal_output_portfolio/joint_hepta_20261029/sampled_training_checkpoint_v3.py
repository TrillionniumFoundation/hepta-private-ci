"""Complete, source-bound model/optimizer/history checkpoints for one run."""

import hashlib
import io
import json
import os
from pathlib import Path

import torch

from .model import tensor_digest


def write_json(path, value, *, replace=False):
    path = Path(path)
    data = (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    if not replace:
        with path.open("xb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        return
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def save_torch(path, value):
    data = io.BytesIO()
    torch.save(value, data)
    raw = data.getvalue()
    with Path(path).open("xb") as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    return hashlib.sha256(raw).hexdigest()


def checkpoint(
    directory,
    model,
    optimizer,
    history,
    completed_updates,
    binding,
    *,
    exported,
    previous=None,
):
    directory = Path(directory)
    name = ("CHECKPOINT" if exported else "RECOVERY") + f"-{completed_updates:04d}.pt"
    payload = {
        "schema": "hepta.sampled-service-training-checkpoint.v3",
        "binding": binding,
        "config": model.config,
        "completed_updates": completed_updates,
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "history": history.state(),
        "torch_rng_state": torch.get_rng_state(),
        "requires_grad": {n: p.requires_grad for n, p in model.named_parameters()},
        "model_sha256": tensor_digest(model.state_dict()),
        "optimizer_sha256": tensor_digest(optimizer.state_dict()),
    }
    if history._active is not None:
        raise ValueError("A completed checkpoint cannot contain an open baseline batch")
    pin = save_torch(directory / name, payload)
    receipt = {
        "path": name,
        "sha256": pin,
        "model_sha256": payload["model_sha256"],
        "optimizer_sha256": payload["optimizer_sha256"],
        "completed_updates": completed_updates,
        "exported": exported,
        "history": history.state(),
        "binding": binding,
    }
    write_json(directory / (name + ".json"), receipt)
    write_json(
        directory / "LATEST.json", receipt, replace=(directory / "LATEST.json").exists()
    )
    if previous and not previous["exported"]:
        # These are this worker's obsolete recovery files, never old user data.
        (directory / previous["path"]).unlink()
    return receipt


def restore_checkpoint(path, expected_sha256, model, optimizer, history, binding):
    path = Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
        raise ValueError("Checkpoint bytes changed")
    value = torch.load(path, map_location="cpu", weights_only=True)
    if value["binding"] != binding or value["config"] != model.config:
        raise ValueError("Checkpoint source/run/model binding differs")
    if value["requires_grad"] != {
        n: p.requires_grad for n, p in model.named_parameters()
    }:
        raise ValueError("Checkpoint trainable parameter inventory differs")
    model.load_state_dict(value["model"], strict=True)
    optimizer.load_state_dict(value["optimizer"])
    if (
        tensor_digest(model.state_dict()) != value["model_sha256"]
        or tensor_digest(optimizer.state_dict()) != value["optimizer_sha256"]
    ):
        raise ValueError("Checkpoint tensor restoration changed values")
    state = value["history"]
    if history._active is not None or state["strength"] != history.strength:
        raise ValueError("Cannot restore an open or different baseline history")
    history.updates = state["completed_updates"]
    history.episodes = state["completed_episodes"]
    history.total = state["residual_sum"]
    if history.state() != state or history.updates != value["completed_updates"]:
        raise ValueError("Restored historical baseline is inconsistent")
    torch.set_rng_state(value["torch_rng_state"])
    return value["completed_updates"]
