"""CPU-only analytical MEM readout compilation for a pinned direct HCSN stem."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from ..direct_stem_20261227.program import SCHEMA, config_for, dct_basis
from ..foundation_20261227.artifacts import CheckpointReader

PATCH_SCHEMA = "hepta.hcsn.episodic-memory-readout.v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compile_patch(model_directory, output):
    """Write real F32 weights. No Torch import, forward, fitting or GPU call."""
    root, output = Path(model_directory), Path(output)
    manifest_bytes = (root / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    metadata = manifest["metadata"]
    if metadata["schema"] != SCHEMA:
        raise ValueError("only the pinned direct-stem construction is supported")
    config = config_for(metadata["preset"])
    width = config.width
    # Parent input projection: sqrt(D)/8 * C[:, :32].
    projection = np.asarray(
        (8.0 / math.sqrt(width)) * dct_basis(width)[:, :32].T, dtype="<f4"
    )
    with CheckpointReader(root) as reader:
        original_weight = reader.read_slice("heads.MEM.weight", 0, 4 * width).reshape(
            4, width
        )
        original_bias = reader.read_slice("heads.MEM.bias", 0, 4)
    arrays = dict(
        original_weight=original_weight,
        original_bias=original_bias,
        weight=projection[:4].copy(),
        bias=np.zeros(4, dtype="<f4"),
        projection=projection,
    )
    output.mkdir(parents=True, exist_ok=False)
    np.savez(output / "weights.npz", **arrays)
    report = {
        "schema": PATCH_SCHEMA,
        "preset": metadata["preset"],
        "width": width,
        "base_manifest_sha256": digest(manifest_bytes),
        "compiler_source_sha256": digest(Path(__file__).read_bytes()),
        "weights_sha256": digest((output / "weights.npz").read_bytes()),
        "arrays": {
            k: {
                "shape": list(v.shape),
                "dtype": str(v.dtype),
                "sha256": digest(v.tobytes()),
            }
            for k, v in arrays.items()
        },
        "changed_parent_scalars": int(
            np.count_nonzero(arrays["weight"] != original_weight)
            + np.count_nonzero(arrays["bias"] != original_bias)
        ),
        "added_readout_scalars": int(projection.size),
        "construction": {
            "device": "cpu",
            "gradient_steps": 0,
            "optimizer_steps": 0,
            "model_forward_calls": 0,
            "label_fitting": False,
            "formula": "(8/sqrt(D))*DCT[:,0:32].T",
        },
        "input_profile": "retrieved-value32-f32-box-v1",
        "output_profile": "decoded-value32-and-MEM-first4-v1",
        "ideal_real_arithmetic_max_abs_error": 0.03 * math.sqrt(config.layers),
        "limits": "Typed numeric memory readout; no language, task-generalization or RSI claim.",
    }
    (output / "manifest.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    return report


def read_patch(directory):
    root = Path(directory)
    report = json.loads((root / "manifest.json").read_text())
    if report.get("schema") != PATCH_SCHEMA:
        raise ValueError("unknown memory readout schema")
    raw = (root / "weights.npz").read_bytes()
    if digest(raw) != report["weights_sha256"]:
        raise ValueError("memory readout bytes changed")
    with np.load(root / "weights.npz", allow_pickle=False) as archive:
        arrays = {name: archive[name].copy() for name in archive.files}
    expected = {"original_weight", "original_bias", "weight", "bias", "projection"}
    if set(arrays) != expected or set(report["arrays"]) != expected:
        raise ValueError("unexpected memory readout tensors")
    width = config_for(report["preset"]).width
    shapes = {
        "original_weight": (4, width),
        "original_bias": (4,),
        "weight": (4, width),
        "bias": (4,),
        "projection": (32, width),
    }
    for name, value in arrays.items():
        if (
            value.dtype != np.dtype("<f4")
            or value.shape != shapes[name]
            or not np.isfinite(value).all()
            or digest(value.tobytes()) != report["arrays"][name]["sha256"]
        ):
            raise ValueError("invalid memory readout tensor: " + name)
    return arrays, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(compile_patch(args.model, args.output), indent=2))
