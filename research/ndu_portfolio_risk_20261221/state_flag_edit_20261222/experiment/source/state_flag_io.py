"""Frozen array inputs and lossless diagnostic artifacts; no deployment mutation."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import torch

from model import JointLowCost, GENERATOR_SHAPES, key
from state_flag_kernel import require


def identity(path):
    before = path.stat()
    require(path.is_file() and not path.is_symlink() and before.st_nlink == 1,
            "ordinary_file_required")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for b in iter(lambda: stream.read(1048576), b""):
            h.update(b)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "file_changed_during_identity")
    return dict(bytes=after.st_size, sha256=h.hexdigest())


def array_sha(value):
    if isinstance(value, torch.Tensor):
        value = value.detach().cpu().numpy()
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def write_arrays(path, arrays):
    values = {k: v.detach().cpu().numpy() if isinstance(v, torch.Tensor) else v
              for k, v in arrays.items()}
    require(not any(v.dtype.hasobject for v in values.values()), "no_pickle_arrays")
    with path.open("xb") as stream:
        np.savez_compressed(stream, **values)
        stream.flush(); os.fsync(stream.fileno())
    return identity(path)


def load_arrays(path):
    with np.load(path, allow_pickle=False) as source:
        return {name: source[name].copy() for name in source.files}


def load_data(path):
    data = load_arrays(path)
    require(set(data) == {"x", "target", "label", "id"}, "data_inventory")
    for name, shape, dtype in (("x", (512, 128), np.float32),
                                ("target", (512, 64), np.float32),
                                ("label", (512,), np.int64), ("id", (512,), np.int64)):
        value = data[name]
        require(value.shape == shape and value.dtype == dtype and np.isfinite(value).all(),
                "data_layout_" + name)
    require(len(set(data["id"].tolist())) == 512 and ((data["label"] >= 0)
            & (data["label"] < 10)).all(), "data_identifiers")
    require(all(((data[k] >= 0) & (data[k] <= 1)).all() for k in ("x", "target")),
            "data_range")
    return {name: torch.from_numpy(value).to(dtype=torch.int64 if name in ("id", "label")
                                            else torch.float64) for name, value in data.items()}


def load_model(folder, seed):
    generator, actor = (load_arrays(folder / n) for n in ("generator.npz", "actor.npz"))
    require(set(generator) == set(GENERATOR_SHAPES), "generator_inventory")
    model = JointLowCost(generator, actor).requires_grad_(False)
    with np.load(folder / "STEP600.npz", allow_pickle=False) as source:
        metadata = json.loads(source["metadata"].tobytes())
        require(metadata["schema"] == "hepta.ndu.selected-checkpoint.v1"
                and metadata["seed"] == seed and metadata["step"] == 600, "step600_binding")
        parameters = dict(model.named_parameters())
        expected = {"parameter::model." + name for name in parameters}
        require({n for n in source.files if n.startswith("parameter::model.")} == expected,
                "checkpoint_model_parameter_inventory")
        for name, parameter in parameters.items():
            old = source["parameter::model." + name]
            require(old.shape == tuple(parameter.shape) and old.dtype == np.float64
                    and old.tobytes() == parameter.detach().numpy().tobytes(),
                    "export_not_exact_step600_" + name)
        for name, buffer in model.named_buffers():
            require(metadata["buffers"][name] == dict(shape=list(buffer.shape),
                    dtype=str(buffer.dtype), sha256=array_sha(buffer)), "checkpoint_buffer_" + name)
    return model, metadata


def model_identity(model):
    return {"parameter::" + n: array_sha(p) for n, p in model.named_parameters()} | {
        "buffer::" + n: array_sha(p) for n, p in model.named_buffers()}


def save_standard_actor(path, model):
    return write_arrays(path, dict(standard_weight=model.alpha, standard_bias=model.beta,
                                   mean=model.mean, scale=model.scale))
