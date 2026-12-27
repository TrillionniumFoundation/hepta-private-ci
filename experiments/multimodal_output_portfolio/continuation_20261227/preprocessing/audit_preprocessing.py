"""Read-only, post-evaluation audit of the frozen digits input representations.

This does not alter preprocessing, fit a model, select a candidate, or claim
that a descriptive difference is a causal explanation for model performance.
"""

import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import struct

import numpy as np


EXPECTED = {
    "train": "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5",
    "adapter": "1845105e11d7e336b5b8d7ec0d9f448fda05cec7e2ff7ce34caf7fbc44535a04",
    "t10k-images-idx3-ubyte.gz": "8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6",
    "t10k-labels-idx1-ubyte.gz": "f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6",
}
EXPECTED_ARRAYS = {
    "id": "81d4d62de92c99b9a9cc37333136b620eda62a6782b839819e70c2a77953b181",
    "label": "88a716383b082eb2ed8c68f6b07709f01d6514e38c75e7659cb72ca65b48493b",
    "noise_sigma": "893a5028773da8b10fca81a4969f5d040b86ef8d00a60af2494ec90b5f608c62",
    "target": "99ad34f43d10668c710178a4916869e3d5fde75c61617529ef36f2261bd58a88",
    "x": "4a79024092ee56f6225e3e3062265afa3da4cfb325569ee01e7a411ade961353",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def corrupt(clean, ids, seed):
    result, sigma_values = [], []
    for row, original_id in zip(clean, ids):
        rng = np.random.default_rng(np.random.SeedSequence([seed, int(original_id)]))
        sigma = (0.05, 0.2, 0.4)[int(rng.integers(3))]
        noisy = np.clip(row + rng.normal(0.0, sigma, 64), 0.0, 1.0)
        visible = rng.random(64) >= 0.3
        result.append(np.concatenate([noisy * visible, visible]))
        sigma_values.append(sigma)
    return np.asarray(result, np.float32), np.asarray(sigma_values, np.float32)


def statistics(data):
    target, x = data["target"].astype(np.float64), data["x"].astype(np.float64)
    mask, ink = x[:, 64:], target.sum(1)
    yy, xx = np.indices((8, 8), dtype=np.float64)
    coordinates = np.stack([yy.ravel() + 0.5, xx.ravel() + 0.5], axis=1)
    if np.any(ink <= 0):
        raise ValueError("Spatial descriptors require a positive ink mass")
    center = target @ coordinates / ink[:, None]
    offsets = coordinates[None, :, :] - center[:, None, :]
    covariance = np.einsum("nk,nki,nkj->nij", target, offsets, offsets) / ink[:, None, None]
    rms_radius = np.sqrt(np.trace(covariance, axis1=1, axis2=2))
    return {
        "rows": len(x), "labels": np.bincount(data["label"], minlength=10).tolist(),
        "target_min": float(target.min()), "target_max": float(target.max()),
        "target_mean": float(target.mean()), "target_std": float(target.std()),
        "target_fraction_above_half": float((target > 0.5).mean()),
        "observed_pixel_mean": float(x[:, :64].mean()),
        "visible_fraction": float(mask.mean()),
        "mask_is_binary": bool(np.isin(mask, (0.0, 1.0)).all()),
        "all_invisible_pixels_are_zero": bool((x[:, :64][mask == 0.0] == 0.0).all()),
        "mean_center_row_col": center.mean(0).tolist(),
        "mean_ink_covariance": covariance.mean(0).tolist(),
        "rms_ink_radius_quantiles": np.quantile(rms_radius, [0, 0.25, 0.5, 0.75, 1]).tolist(),
        "ink_mass_quantiles": np.quantile(ink, [0, 0.25, 0.5, 0.75, 1]).tolist(),
        "mean_target_image": target.mean(0).tolist(),
        "mean_target_image_by_label": {
            str(label): target[data["label"] == label].mean(0).tolist() for label in range(10)
        },
        "pixel_histogram_bins": np.linspace(0.0, 1.0, 21).tolist(),
        "pixel_histogram_counts": np.histogram(target, np.linspace(0.0, 1.0, 21))[0].tolist(),
        "descriptor_scope": "Fixed datasets only; spatial coordinates are 8x8 pixel centers, not a causal performance decomposition",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--mnist-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    files = {"train": args.train, "adapter": args.adapter}
    files.update({name: args.mnist_dir / name for name in EXPECTED if name.endswith(".gz")})
    identities = {key: digest(path) for key, path in files.items()}
    if identities != EXPECTED:
        raise ValueError("Input source or raw data identity mismatch")
    spec = importlib.util.spec_from_file_location("frozen_adapter", args.adapter)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    with np.load(args.train, allow_pickle=False) as archive:
        train = {name: archive[name].copy() for name in archive.files}
    train_replay, _ = corrupt(train["target"], train["id"], 20261220)
    if not np.array_equal(train_replay, train["x"]):
        raise AssertionError("Original corruption does not replay bitwise")
    raw_images = gzip.decompress(files["t10k-images-idx3-ubyte.gz"].read_bytes())
    raw_labels = gzip.decompress(files["t10k-labels-idx1-ubyte.gz"].read_bytes())
    if struct.unpack(">4I", raw_images[:16]) != (2051, 10000, 28, 28):
        raise ValueError("Unexpected MNIST image header")
    if struct.unpack(">2I", raw_labels[:8]) != (2049, 10000):
        raise ValueError("Unexpected MNIST label header")
    images = np.frombuffer(raw_images[16:], dtype=np.uint8).reshape(10000, 28, 28)
    labels = np.frombuffer(raw_labels[8:], dtype=np.uint8).astype(np.int64)
    clean = adapter.area_average_28_to_8(images)
    weights = np.array([[max(0, min(7 * (j + 1), 2 * (i + 1)) - max(7 * j, 2 * i)) / 7
                         for i in range(28)] for j in range(8)], dtype=np.float64)
    independent = (weights @ (images.astype(np.float64) / 255.0) @ weights.T).astype(np.float32).reshape(10000, 64)
    if not np.array_equal(independent, clean):
        raise AssertionError("Independent fixed area mapping disagrees")
    ids = np.arange(10000, dtype=np.int64)
    x, sigma = corrupt(clean, ids, 2026122701)
    adapter_x, adapter_sigma = adapter.corrupt_mnist(clean, ids)
    if not np.array_equal(x, adapter_x) or not np.array_equal(sigma, adapter_sigma):
        raise AssertionError("Independent MNIST corruption disagrees")
    mnist = {"x": x, "target": clean, "label": labels, "id": ids, "noise_sigma": sigma}
    array_identities = {key: adapter.array_identity(value) for key, value in mnist.items()}
    if array_identities != EXPECTED_ARRAYS:
        raise AssertionError("Descriptive audit is not on the frozen evaluation inputs")
    result = {
        "schema": "hepta.ndu.post-evaluation-preprocessing-audit.v1",
        "source_sha256": digest(__file__), "input_sha256": identities,
        "mnist_array_identities": array_identities,
        "original_corruption_replays_bitwise": True,
        "mnist_independent_area_and_corruption_replay_bitwise": True,
        "both_input_layouts": "64 nonnegative corrupted gray pixels followed by 64 binary visibility bits",
        "original_training": statistics(train), "frozen_mnist_evaluation": statistics(mnist),
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "scope": "Post-evaluation descriptive audit. No source, candidate, data, score or frozen comparison modified. No causal or population claim.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(args.output), "sha256": digest(args.output),
                      "checks_passed": True, "training_rows": 1078, "mnist_rows": 10000}))


if __name__ == "__main__":
    main()
