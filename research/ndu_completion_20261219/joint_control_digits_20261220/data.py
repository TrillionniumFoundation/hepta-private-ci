"""Freeze real digits, fixed corruptions and separate evaluation inputs/targets."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import sklearn
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split


SEED = 20261220
NOISE_LEVELS = (0.05, 0.2, 0.4)
MASK_PROBABILITY = 0.3


def array_identity(array):
    """Hash shape, dtype and C-order contents without a pickle representation."""
    array = np.ascontiguousarray(array)
    header = json.dumps(
        {"shape": list(array.shape), "dtype": array.dtype.str}, sort_keys=True
    ).encode()
    return hashlib.sha256(header + b"\0" + array.tobytes()).hexdigest()


def prepare(destination):
    """Create one new immutable-by-convention preparation; never overwrite files."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    digits = load_digits()
    clean = (digits.data / 16.0).astype(np.float32)
    labels = digits.target.astype(np.int64)
    ids = np.arange(len(labels), dtype=np.int64)
    train, remainder = train_test_split(
        ids, test_size=0.4, stratify=labels, random_state=SEED
    )
    validation, test = train_test_split(
        remainder, test_size=0.5, stratify=labels[remainder], random_state=SEED
    )
    split_ids = {"train": train, "validation": validation, "test": test}
    inputs = np.empty((len(labels), 128), dtype=np.float32)
    sigmas = np.empty(len(labels), dtype=np.float32)
    for sample_id in ids:
        rng = np.random.default_rng(np.random.SeedSequence([SEED, int(sample_id)]))
        sigma = NOISE_LEVELS[int(rng.integers(len(NOISE_LEVELS)))]
        noisy = np.clip(clean[sample_id] + rng.normal(0.0, sigma, 64), 0.0, 1.0)
        visible = rng.random(64) >= MASK_PROBABILITY
        inputs[sample_id, :64] = noisy * visible
        inputs[sample_id, 64:] = visible
        sigmas[sample_id] = sigma
    assert clean.shape == (1797, 64) and inputs.shape == (1797, 128)
    assert set(train).isdisjoint(validation) and set(train).isdisjoint(test)
    assert set(validation).isdisjoint(test)
    assert sorted(np.concatenate(list(split_ids.values())).tolist()) == ids.tolist()
    assert np.isfinite(inputs).all() and ((inputs >= 0) & (inputs <= 1)).all()
    memberships = {int(i): split for split, selected in split_ids.items() for i in selected}
    image_groups = {}
    for sample_id in ids:
        digest = array_identity(digits.data[sample_id])
        image_groups.setdefault(digest, []).append(int(sample_id))
    duplicates = [group for group in image_groups.values() if len(group) > 1]
    cross_split_duplicates = [
        group for group in duplicates if len({memberships[i] for i in group}) > 1
    ]
    destination.mkdir(parents=True, exist_ok=False)
    files = {}
    for split, selected in split_ids.items():
        if split == "train":
            bundles = {
                "train.npz": {
                    "x": inputs[selected], "target": clean[selected],
                    "label": labels[selected], "id": selected,
                }
            }
        else:
            bundles = {
                f"{split}_inputs.npz": {"x": inputs[selected], "id": selected},
                f"{split}_targets.npz": {
                    "target": clean[selected], "label": labels[selected], "id": selected,
                },
            }
        for name, arrays in bundles.items():
            path = destination / name
            with path.open("xb") as handle:
                np.savez_compressed(handle, **arrays)
            files[name] = {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
                "arrays": {
                    key: {"shape": list(value.shape), "dtype": value.dtype.str,
                          "sha256": array_identity(value)}
                    for key, value in sorted(arrays.items())
                },
            }
    manifest = {
        "schema": "hepta.ndu.joint-digits.data.v1",
        "dataset": "sklearn.datasets.load_digits", "samples": len(labels),
        "raw_data_sha256": array_identity(digits.data),
        "raw_labels_sha256": array_identity(labels),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "split_seed": SEED, "split_method": "60/20/20 label-stratified sample split",
        "writer_independent": False,
        "split_counts": {name: len(selected) for name, selected in split_ids.items()},
        "split_ids": {name: selected.tolist() for name, selected in split_ids.items()},
        "split_label_counts": {
            name: np.bincount(labels[selected], minlength=10).tolist()
            for name, selected in split_ids.items()
        },
        "duplicate_clean_image_groups": duplicates,
        "cross_split_duplicate_clean_image_groups": cross_split_duplicates,
        "duplicate_check": "exact raw image bytes; does not establish writer independence",
        "corruption": {
            "seed_sequence": "[20261220, original_sample_id]",
            "noise_sigma_choices": list(NOISE_LEVELS),
            "noise_sigma_sha256": array_identity(sigmas),
            "mask_probability": MASK_PROBABILITY,
            "order": "choose sigma, add Gaussian noise, clip, draw visibility, mask",
            "input_layout": "64 observed pixels followed by 64 visibility bits",
            "fixed_per_sample": True,
        },
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scikit_learn": sklearn.__version__},
        "files": files,
    }
    with (destination / "manifest.json").open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.output_dir)
    print(json.dumps({"output_dir": str(args.output_dir),
                      "split_counts": result["split_counts"],
                      "file_sha256": {k: v["sha256"] for k, v in result["files"].items()}},
                     sort_keys=True))


if __name__ == "__main__":
    main()
