"""CPU-only construction of explicit HCSN tensors and protected affine rules.

No samples, teacher model, random initializer, autodiff, optimizer or GPU API.
The tensor count is storage capacity, not learned knowledge or effective rank.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rsi_stem_20261227"))
from config import HCSNConfig, parameter_manifest
from rules import INPUT_NAMES, RULE_NAMES, make_rules

PRESETS = {"tiny": (3, 64), "0.1B": (24, 1024),
           "0.5B": (30, 2048), "1B": (38, 2560)}
SCHEMA = "hepta.hcsn.direct-programmed.v1"


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def basis(width):
    """Q is the transpose of the orthonormal type-II DCT matrix."""
    positions = np.arange(width, dtype=np.float64)[:, None] + 0.5
    frequencies = np.arange(width, dtype=np.float64)[None, :]
    q = np.cos((np.pi / width) * positions * frequencies)
    q *= np.sqrt(2.0 / width)
    q[:, 0] /= np.sqrt(2.0)
    return q


def compile_model(preset, output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    layers, width = PRESETS[preset]
    rules, rule_bias, rule_metadata = make_rules()
    config = HCSNConfig(width=width, layers=layers, input_dim=len(INPUT_NAMES),
                        heads={"rules": {"kind": "mse", "dim": len(RULE_NAMES)}},
                        initial_boundary=0.375, initial_ready=1.0)
    q = basis(width)
    semantic = q[:, :len(INPUT_NAMES)]
    projector = np.eye(width) - semantic @ semantic.T
    projector32 = projector.astype("<f4")
    semantic32 = semantic.astype("<f4")
    expected = {t["name"]: t for t in parameter_manifest(config)}
    tensors = []

    def write(name, values):
        array = np.asarray(values, dtype="<f4", order="C")
        if list(array.shape) != expected[name]["shape"] or not np.isfinite(array).all():
            raise ValueError("Invalid constructed tensor: " + name)
        filename = name + ".npy"
        path = output / filename
        with path.open("xb") as stream:
            np.save(stream, array, allow_pickle=False)
            stream.flush()
        tensors.append({"name": name, "path": filename,
                        "shape": list(array.shape), "dtype": "float32",
                        "elements": int(array.size),
                        "nonzero_elements": int(np.count_nonzero(array)),
                        "size_bytes": path.stat().st_size, "sha256": digest(path)})

    write("input_projection.weight", semantic)
    write("input_projection.bias", np.zeros(width))
    indices = np.arange(width)
    gains = []
    for layer in range(layers):
        for site, amplitude, multiplier in (("drive", 0.35, 3),
                                           ("time", 0.125, 5),
                                           ("gate", 0.25, 7)):
            rows = (indices + multiplier * (layer + 1)) % width
            columns = (indices + (multiplier + 2) * (layer + 1)) % width
            signs = np.where((indices + layer + multiplier) % 2 == 0, 1., -1.)
            matrix = amplitude * q[rows][:, columns] * signs[None, :]
            write(f"blocks.{layer}.{site}.weight", matrix)
            if site == "time":
                duration = 0.08 + 0.82 * layer / max(layers - 1, 1)
                fraction = (duration - config.dt_min) / (config.dt_max - config.dt_min)
                bias = np.full(width, np.log(fraction / (1 - fraction)))
            elif site == "drive":
                bias = 0.1 * np.cos((indices + 0.5) * np.pi * (layer + 1) / width)
            else:
                bias = np.full(width, -0.25 + 0.5 * layer / max(layers - 1, 1))
            write(f"blocks.{layer}.{site}.bias", bias)
        gain = 0.04 + 0.04 * (layer + 1) / layers
        gains.append(gain)
        write(f"blocks.{layer}.out.weight", gain * projector)
        write(f"blocks.{layer}.out.bias", np.zeros(width))
        print(json.dumps({"preset": preset, "layer_written": layer + 1,
                          "layers": layers}), flush=True)
    write("heads.rules.weight", rules @ semantic.T)
    write("heads.rules.bias", rule_bias)
    observed = {t["name"] for t in tensors}
    if observed != set(expected):
        raise AssertionError("Tensor inventory is incomplete")
    source_files = [HERE / "compile_weights.py", HERE / "rules.py",
                    HERE.parent / "rsi_stem_20261227" / "config.py",
                    HERE.parent / "rsi_stem_20261227" / "model.py"]
    manifest = {
        "schema": SCHEMA, "construction_kind": "explicit_analytic_cpu_program",
        "preset": preset, "config": asdict(config), "rule_contract": rule_metadata,
        "upstream_stem_commit": "143a05e75e0c2bc3bb2b7d23196316dff5968eb0",
        "source_hashes": {str(p.relative_to(HERE.parent)): digest(p) for p in source_files},
        "tensors": tensors, "total_parameters": sum(t["elements"] for t in tensors),
        "nonzero_parameters": sum(t["nonzero_elements"] for t in tensors),
        "tensor_payload_bytes": 4 * sum(t["elements"] for t in tensors),
        "maximum_shard_bytes": max(t["size_bytes"] for t in tensors),
        "construction_seconds": time.monotonic() - started,
        "construction_device": "cpu", "gpu_weight_updates": 0,
        "optimization_steps": 0, "training_examples": 0,
        "learned_parameters": 0, "installed_affine_rules": len(RULE_NAMES),
        "semantic_dimension": len(INPUT_NAMES), "out_matrix_rank_in_exact_arithmetic": width - len(INPUT_NAMES),
        "design": {"basis": "orthonormal DCT-II transpose",
                   "out_weights": "gain[layer] * (I - E E.T)",
                   "out_gains": gains, "input_projection": "E",
                   "head_weights": "B E.T", "rule_nonzero_coefficients": int(np.count_nonzero(rules)),
                   "dense_scalars_are_independent_learned_knowledge": False,
                   "rule_outputs_depend_on_nonlinear_branch_in_exact_arithmetic": False},
        "numerical_construction_checks": {
            "semantic_gram_error_fp64": float(np.max(np.abs(semantic.T @ semantic - np.eye(len(INPUT_NAMES))))),
            "semantic_gram_error_stored_fp32": float(np.max(np.abs(semantic32.astype(float).T @ semantic32 - np.eye(len(INPUT_NAMES))))),
            "projector_leakage_fp32": float(np.max(np.abs(semantic32.astype(float).T @ projector32)))},
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "platform": platform.platform()},
        "validation_scope": "Constructed tensors only; separate forward, edit, task and integration results required.",
    }
    manifest["identity"] = hashlib.sha256(canonical(manifest)).hexdigest()
    (output / "manifest.json").write_bytes(canonical(manifest) + b"\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preset", required=True, choices=PRESETS)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = compile_model(args.preset, args.output)
    print(json.dumps({k: result[k] for k in ("preset", "identity", "total_parameters",
                     "tensor_payload_bytes", "construction_seconds")}))
