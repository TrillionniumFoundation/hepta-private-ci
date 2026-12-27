"""CPU compression of the three exact authored dense programs, without fitting.

This is a different storage/execution profile, not another billion-parameter
model. Every parent matrix is checked against its declared construction before
replacing dense DCT and projection matrices by analytic factors. FP32 forward
equivalence requires the separate qualification: reassociation changes rounding.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from compile_weights import HERE, PRESETS, basis, canonical, digest
from config import HCSNConfig, parameter_manifest
from evaluate import read_manifest, read_tensor
from rules import INPUT_NAMES, RULE_NAMES, make_rules

SCHEMA = "hepta.hcsn.authored-structured.v1"
SOURCE_NAMES = {"compile_structured.py", "structured_model.py", "compile_weights.py",
                "rules.py", "evaluate.py"}
UPSTREAM_SOURCE_NAMES = {"direct_programmed_stem_20261227/compile_weights.py",
                         "direct_programmed_stem_20261227/rules.py",
                         "rsi_stem_20261227/config.py", "rsi_stem_20261227/model.py"}
SCOPE = ("Analytic factorization of the authored construction before FP32 rounding; "
         "stored FP32 forward is separately qualified, not bitwise identical.")


def validated_profile(preset, supplied):
    if type(preset) is not str or preset not in PRESETS or type(supplied) is not dict:
        raise ValueError("Unknown structured construction profile")
    layers, width = PRESETS[preset]
    expected = HCSNConfig(width=width, layers=layers, input_dim=len(INPUT_NAMES),
        heads={"rules": {"kind": "mse", "dim": len(RULE_NAMES)}},
        initial_boundary=0.375, initial_ready=1.0)
    actual = HCSNConfig(**supplied)
    if canonical(supplied) != canonical(asdict(expected)) or asdict(actual) != asdict(expected):
        raise ValueError("Unsupported structured dynamics profile")
    return expected


def factor_inventory(config):
    width, layers = config.width, config.layers
    shapes = {"input_projection.weight": [width, len(INPUT_NAMES)],
              "input_projection.bias": [width],
              "heads.rules.weight": [len(RULE_NAMES), width],
              "heads.rules.bias": [len(RULE_NAMES)],
              "rotation.real": [width], "rotation.imag": [width],
              "alternating_sign": [width], "out_gains": [layers]}
    shapes.update({f"blocks.{layer}.{site}.bias": [width]
                   for layer in range(layers) for site in ("drive", "time", "gate")})
    return {name: {"shape": shape, "dtype": "float32"} for name, shape in shapes.items()}


def checked_parent_layout(manifest):
    config = validated_profile(manifest["preset"], manifest["config"])
    if set(manifest["source_hashes"]) != UPSTREAM_SOURCE_NAMES:
        raise ValueError("Incomplete parent construction source inventory")
    expected = {row["name"]: row for row in parameter_manifest(config)}
    rows = manifest["tensors"]
    actual = {row["name"]: row for row in rows}
    if len(actual) != len(rows) or set(actual) != set(expected):
        raise ValueError("Parent tensor inventory differs from the executable profile")
    for name, row in actual.items():
        spec = expected[name]
        if (canonical(row["shape"]) != canonical(spec["shape"])
                or type(row["elements"]) is not int or row["elements"] != spec["parameters"]
                or row["dtype"] != "float32" or row["path"] != name + ".npy"):
            raise ValueError("Parent tensor layout differs: " + name)
    count = sum(row["parameters"] for row in expected.values())
    if (type(manifest["total_parameters"]) is not int or manifest["total_parameters"] != count
            or type(manifest["tensor_payload_bytes"]) is not int
            or manifest["tensor_payload_bytes"] != 4 * count):
        raise ValueError("Parent parameter or payload count differs")
    return config, actual


def compile_structured(parent, output):
    started = time.monotonic()
    root, manifest = read_manifest(parent)
    target = Path(output).resolve()
    if target.exists():
        raise FileExistsError(target)
    if target == root or root in target.parents:
        raise ValueError("Structured output must be outside the immutable parent")
    config, by_name = checked_parent_layout(manifest)
    width, layers = config.width, config.layers
    q = basis(width)
    semantic = q[:, :config.input_dim]
    projector = np.eye(width) - semantic @ semantic.T
    arrays, visited, nonzero = {}, [], []

    def read(name, expected=None):
        row = by_name[name]
        value = read_tensor(root, row)
        count = int(np.count_nonzero(value))
        if (value.size != row["elements"] or type(row["size_bytes"]) is not int
                or (root / row["path"]).stat().st_size != row["size_bytes"]
                or type(row["nonzero_elements"]) is not int or row["nonzero_elements"] != count):
            raise ValueError("Parent actual element/file/nonzero count differs")
        if expected is not None and not np.array_equal(value, np.asarray(expected, dtype="<f4")):
            raise ValueError("Parent is not the admitted authored operator: " + name)
        visited.append(name)
        nonzero.append(count)
        return value

    rules, rule_bias, _ = make_rules()
    for name, expected in {"input_projection.weight": semantic,
                           "input_projection.bias": np.zeros(width),
                           "heads.rules.weight": rules @ semantic.T,
                           "heads.rules.bias": rule_bias}.items():
        arrays[name] = read(name, expected)
    indices = np.arange(width)
    gains = []
    for layer in range(layers):
        for site, amplitude, multiplier in (("drive", .35, 3), ("time", .125, 5), ("gate", .25, 7)):
            rows = (indices + multiplier * (layer + 1)) % width
            columns = (indices + (multiplier + 2) * (layer + 1)) % width
            signs = np.where((indices + layer + multiplier) % 2 == 0, 1., -1.)
            expected = amplitude * q[rows][:, columns] * signs[None, :]
            read(f"blocks.{layer}.{site}.weight", expected)
            if site == "time":
                duration = .08 + .82 * layer / max(layers - 1, 1)
                fraction = (duration - config.dt_min) / (config.dt_max - config.dt_min)
                bias = np.full(width, np.log(fraction / (1 - fraction)))
            elif site == "drive":
                bias = .1 * np.cos((indices + .5) * np.pi * (layer + 1) / width)
            else:
                bias = np.full(width, -.25 + .5 * layer / max(layers - 1, 1))
            arrays[f"blocks.{layer}.{site}.bias"] = read(f"blocks.{layer}.{site}.bias", bias)
        gain = .04 + .04 * (layer + 1) / layers
        read(f"blocks.{layer}.out.weight", gain * projector)
        read(f"blocks.{layer}.out.bias", np.zeros(width))
        gains.append(gain)
    if set(visited) != set(by_name):
        raise ValueError("Unconsumed parent tensors")
    if type(manifest["nonzero_parameters"]) is not int or sum(nonzero) != manifest["nonzero_parameters"]:
        raise ValueError("Parent total nonzero count differs")
    # An even extension of length 2D gives Q z = irfft(rot * z)[:D].
    rotation = np.exp(1j * np.pi * indices / (2 * width)) * np.sqrt(2 * width)
    rotation[0] *= np.sqrt(2)
    arrays["rotation.real"] = rotation.real.astype("<f4")
    arrays["rotation.imag"] = rotation.imag.astype("<f4")
    arrays["alternating_sign"] = np.where(indices % 2 == 0, 1., -1.).astype("<f4")
    arrays["out_gains"] = np.asarray(gains, dtype="<f4")
    inventory = factor_inventory(config)
    if set(arrays) != set(inventory) or any(list(v.shape) != inventory[k]["shape"] for k, v in arrays.items()):
        raise AssertionError("Constructed factor layout differs")
    target.mkdir(parents=True, exist_ok=False)
    with (target / "factors.npz").open("xb") as stream:
        np.savez(stream, **arrays)
    result = {
        "schema": SCHEMA, "parent_identity": manifest["identity"],
        "parent_manifest_sha256": digest(root / "manifest.json"),
        "parent_stored_parameters": manifest["total_parameters"],
        "parent_tensor_payload_bytes": manifest["tensor_payload_bytes"],
        "config": asdict(config), "preset": manifest["preset"],
        "factor_path": "factors.npz", "factor_sha256": digest(target / "factors.npz"),
        "factor_file_bytes": (target / "factors.npz").stat().st_size,
        "stored_float32_scalars": sum(x.size for x in arrays.values()),
        "factor_payload_bytes": sum(x.nbytes for x in arrays.values()),
        "inventory": inventory,
        "verified_parent_tensor_count": len(visited),
        "verified_every_dense_matrix_against_construction": True,
        "source_hashes": {name: digest(HERE / name) for name in sorted(SOURCE_NAMES)},
        "upstream_source_hashes": manifest["source_hashes"],
        "construction_device": "cpu", "training_examples": 0, "optimizer_steps": 0,
        "gpu_weight_updates": 0, "construction_seconds": time.monotonic() - started,
        "scope": SCOPE,
        "general_foundation_capability": False,
    }
    result["identity"] = hashlib.sha256(canonical(result)).hexdigest()
    (target / "manifest.json").write_bytes(canonical(result) + b"\n")
    print(json.dumps({k: result[k] for k in ("preset", "identity", "stored_float32_scalars",
                                           "factor_payload_bytes", "construction_seconds")}))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    compile_structured(args.parent, args.output)
