"""Lossless, pickle-free retention for the fixed generator qualification."""

import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from generator_owner import complete_payload
from law_consistent_sampler import tensor_tree_digest


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def retain_tree(directory, label, tree):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    tree, arrays = complete_payload(tree), {}

    def encode(value):
        if torch.is_tensor(value):
            key = f"array_{len(arrays):04d}"
            arrays[key] = value.detach().cpu().contiguous().numpy().copy()
            return {"tensor": key}
        if isinstance(value, dict):
            return {"dict": [[key, encode(child)] for key, child in value.items()]}
        if isinstance(value, (tuple, list)):
            return {type(value).__name__: [encode(child) for child in value]}
        require(value is None or type(value) in (bool, int, float, str), "Undeclared result metadata type")
        return {"scalar": value}

    structure = encode(tree)
    path = directory / (label + ".npz")
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    schema_path = directory / (label + ".json")
    write_json(schema_path, structure)
    with np.load(path, allow_pickle=False) as stored:
        require(set(stored.files) == set(arrays), "An actual result array was not retained")
        for key, array in arrays.items():
            require(stored[key].dtype == array.dtype and stored[key].shape == array.shape
                    and stored[key].tobytes() == array.tobytes(), "An actual result changed during NPZ readback")

        def decode(node):
            if "tensor" in node:
                return torch.from_numpy(stored[node["tensor"]].copy())
            if "dict" in node:
                return {key: decode(child) for key, child in node["dict"]}
            if "tuple" in node:
                return tuple(decode(child) for child in node["tuple"])
            if "list" in node:
                return [decode(child) for child in node["list"]]
            return node["scalar"]

        restored = decode(json.loads(schema_path.read_text()))
        require(tensor_tree_digest(restored) == tensor_tree_digest(tree), "Complete retained result reconstruction changed")
    return {"npz": str(path), "schema": str(schema_path), "npz_sha256": file_sha(path),
            "schema_sha256": file_sha(schema_path), "tree_sha256": tensor_tree_digest(tree),
            "arrays": len(arrays), "exact_readback": True}


class Recorder:
    def __init__(self, directory):
        self.directory, self.rows = Path(directory), []

    def __call__(self, kind, ordinal, primal, binding, identity):
        receipt = retain_tree(self.directory, f"primal-{ordinal:02d}", primal)
        binding_path = self.directory / f"binding-{ordinal:02d}.json"
        write_json(binding_path, binding)
        self.rows.append({"kind": kind, "ordinal": ordinal, "primal_sha256": identity,
                          "binding": str(binding_path), "binding_sha256": file_sha(binding_path), **receipt})


def retain_gradients(directory, label, named, gradients):
    names = [name for name, _ in named]
    tree = {name: gradient for name, gradient in zip(names, gradients, strict=True)}
    receipt = retain_tree(directory, label, tree)
    return {**receipt, "parameter_names": names,
            "none_parameters": [name for name, gradient in tree.items() if gradient is None],
            "blocks": len(names), "present_blocks": sum(value is not None for value in gradients),
            "present_scalars": sum(value.numel() for value in gradients if value is not None)}
