"""Real frozen digits forward/rollout bridge with separate offline scoring.

The model emits a digit token and 64 image pixels. It has no natural-language,
audio, or video decoder. All inference functions accept observed inputs only.
"""

import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import time
import urllib.request

import numpy as np


LEGACY_HASHES = {
    "canonical_generator.py": "0702503d7f6b86715f133b93dc4d706d28cbe04f3d629ad490b72c9b8d876a67",
    "qualification.py": "17c7aa0dc5c7dcd312136541da6ee14006cfd4b7ee38ea3f30f38ccde0467f8b",
}
STRATEGIES = (
    "direct_root_only", "direct_all_heads", "original_RN_dynamic",
    "matched_RN_joint_train",
    "static_STOP", "static_T", "static_TI", "static_I", "static_IT",
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_identity(value):
    value = np.ascontiguousarray(value)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str},
                        sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def jsonable(value):
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(jsonable(value), handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def read_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def module_from_path(path, name, expected_sha256=None):
    if expected_sha256 is not None and sha256(path) != expected_sha256:
        raise ValueError("Source identity mismatch: " + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def prepare_policy(policy):
    result = dict(policy)
    for name, width in (("root", 2), ("after_t", 1), ("after_i", 1)):
        result[name] = dict(policy[name])
        for key, shape in (("weight", (10, 100, width)), ("bias", (10, width))):
            value = np.asarray(policy[name][key], np.float64)
            if value.shape != shape or not np.isfinite(value).all():
                raise ValueError("Invalid fixed-family policy tensor: " + name + "." + key)
            result[name][key] = value
    if result["width"] != 100 or not np.isfinite(float(result["margin"])):
        raise ValueError("Invalid policy width or margin")
    return result


class FrozenDigits:
    """A wrapper around byte-pinned source and weights, without weight changes."""

    def __init__(self, root, legacy_source, checkpoint_seed, protocol):
        self.root = Path(root)
        self.seed = int(checkpoint_seed)
        if self.seed not in protocol["frozen_checkpoint_seeds"]:
            raise ValueError("Unregistered checkpoint seed")
        for name, digest in protocol["source_sha256"].items():
            if sha256(self.root / name) != digest:
                raise ValueError("Frozen input source mismatch: " + name)
        self.canonical = module_from_path(
            Path(legacy_source) / "canonical_generator.py", "canonical_generator",
            LEGACY_HASHES["canonical_generator.py"])
        self.qualification = module_from_path(
            Path(legacy_source) / "qualification.py", "qualification",
            LEGACY_HASHES["qualification.py"])
        self.model, self.old_fitter = self.canonical.load_pinned(self.root)
        checkpoint = self.root / "old_bundle/run/training" / f"seed_{self.seed}" / "joint.npz"
        if sha256(checkpoint) != protocol["checkpoint_sha256"][str(self.seed)]:
            raise ValueError("Frozen checkpoint identity mismatch")
        self.weights = self.model.load_weights(checkpoint)
        old_path = self.root / "v2_selection/policies.json"
        if sha256(old_path) != protocol["fitting"]["old_policy_sha256"]:
            raise ValueError("Archived baseline policy identity mismatch")
        old = json.loads(old_path.read_text())[str(self.seed)]
        if old["checkpoint_sha256"] != sha256(checkpoint):
            raise ValueError("Archived policy/checkpoint mismatch")
        self.incumbent = prepare_policy(old["policies"]["100"])
        self.old_deployment = {"dynamic": bool(old["fallback_dynamic"]),
                               "static_route": old["static_route"]}
        self.protocol = protocol

    def training_data(self):
        contract = self.protocol["data_roles"]["original_training"]
        path = self.root / contract["path"]
        if sha256(path) != contract["sha256"]:
            raise ValueError("Original training identity changed")
        data = read_npz(path)
        if len(data["id"]) != contract["rows"] or len(np.unique(data["id"])) != len(data["id"]):
            raise ValueError("Original training row identity changed")
        return data

    def forward_tree(self, observed_inputs):
        """Enumerate the actual generator transition law without target access."""
        x = np.asarray(observed_inputs, np.float32)
        if x.ndim != 2 or x.shape[1] != 128 or not len(x) or not np.isfinite(x).all():
            raise ValueError("Expected nonempty finite visible inputs [N,128]")
        return self.canonical.build_tree(self.model, self.weights, x)

    def offline_rewards(self, tree, clean_targets, true_labels):
        """Ground truth enters only this separate training/evaluation function."""
        return self.model.quality(tree, clean_targets, true_labels)

    def qualify(self, train, policy=None):
        return self.qualification.qualify_rows(self.model, self.weights, train, policy)

    def execute(self, observed_inputs, original_ids, specifications, dataset_code):
        """Run the actual selected path; signature deliberately excludes targets."""
        n = len(observed_inputs)
        if len(original_ids) != n:
            raise ValueError("Input/ID length mismatch")
        shape = (len(specifications), n)
        outputs = {
            "token": np.empty(shape, np.int8),
            "image": np.empty(shape + (64,), np.float32),
            "route": np.empty(shape, np.int8),
            "macs": np.empty(shape, np.int32),
            "forced_stop": np.empty(shape, bool),
            "trace_length": np.empty(shape, np.int8),
            "trace_token": np.full(shape + (2,), -1, np.int8),
            "trace_action": np.full(shape + (2,), -1, np.int8),
            "trace_spent_before": np.zeros(shape + (2,), np.int32),
            "trace_controller_macs": np.zeros(shape + (2,), np.int16),
            "trace_scores": np.zeros(shape + (2, 2), np.float64),
            "trace_score_count": np.zeros(shape + (2,), np.int8),
        }
        started = time.monotonic()
        for strategy, (_, spec) in enumerate(specifications):
            for row, (x, original_id) in enumerate(zip(observed_inputs, original_ids)):
                rng = np.random.default_rng(np.random.SeedSequence(
                    [2026122702, int(dataset_code), self.seed, int(original_id)]))
                actual = self.model.rollout(self.weights, x, spec.get("policy", {}), rng,
                                            static_route=spec.get("route"))
                index = (strategy, row)
                for name in ("token", "image", "macs", "forced_stop"):
                    outputs[name][index] = actual[name]
                outputs["route"][index] = self.canonical.ROUTES.index(actual["route"])
                outputs["trace_length"][index] = len(actual["trace"])
                for step, trace in enumerate(actual["trace"]):
                    trace_index = index + (step,)
                    for name in ("token", "spent_before", "controller_macs"):
                        outputs["trace_" + name][trace_index] = trace[name]
                    outputs["trace_action"][trace_index] = ("STOP", "T", "I").index(trace["action"])
                    if trace["scores"] is not None:
                        count = len(trace["scores"])
                        outputs["trace_score_count"][trace_index] = count
                        outputs["trace_scores"][trace_index][:count] = trace["scores"]
        if outputs["macs"].max() > 18000 or not np.isfinite(outputs["image"]).all():
            raise AssertionError("Actual output violated finite-pixel/hard-budget contract")
        return outputs, time.monotonic() - started

    def score_actual(self, outputs, clean_targets, true_labels):
        quality = np.empty(outputs["token"].shape, np.float64)
        for strategy, row in np.ndindex(quality.shape):
            quality[strategy, row] = self.qualification.realized_quality(
                {"token": outputs["token"][strategy, row], "image": outputs["image"][strategy, row]},
                clean_targets[row], true_labels[row])
        return {"quality": quality, "utility": quality - self.canonical.FEE * outputs["macs"]}


def specifications(candidates, incumbent):
    specs = [(name, {"policy": prepare_policy(candidates[name])}) for name in STRATEGIES[:2]]
    specs.append(("original_RN_dynamic", {"policy": incumbent}))
    specs.append(("matched_RN_joint_train", {"policy": prepare_policy(candidates["matched_RN_joint_train"])}))
    specs.extend((name, {"route": route}) for name, route in
                 zip(STRATEGIES[4:], ("", "T", "TI", "I", "IT")))
    return specs


def area_average_28_to_8(images):
    """Fixed pixel-area map; no labels, crop, inferred center, or learned scale."""
    array = np.asarray(images)
    if array.dtype != np.uint8 or array.ndim != 3 or array.shape[1:] != (28, 28):
        raise ValueError("Expected MNIST uint8 [N,28,28]")
    left = np.maximum(3.5 * np.arange(8)[:, None], np.arange(28)[None, :])
    right = np.minimum(3.5 * (np.arange(8)[:, None] + 1), np.arange(28)[None, :] + 1)
    matrix = np.maximum(0.0, right - left) / 3.5
    resized = matrix @ (array.astype(np.float64) / 255.0) @ matrix.T
    return resized.astype(np.float32).reshape(len(array), 64)


def corrupt_mnist(clean, ids):
    inputs = np.empty((len(clean), 128), np.float32)
    sigmas = np.empty(len(clean), np.float32)
    for row, original_id in enumerate(ids):
        rng = np.random.default_rng(np.random.SeedSequence([2026122701, int(original_id)]))
        sigma = (0.05, 0.2, 0.4)[int(rng.integers(3))]
        noisy = np.clip(clean[row] + rng.normal(0.0, sigma, 64), 0.0, 1.0)
        visible = rng.random(64) >= 0.3
        inputs[row, :64] = noisy * visible
        inputs[row, 64:] = visible
        sigmas[row] = sigma
    return inputs, sigmas


def duplicate_count(rows):
    identities = [hashlib.sha256(np.ascontiguousarray(row).tobytes()).hexdigest() for row in rows]
    return len(identities) - len(set(identities))


def mnist_test_from_verified_files(directory, protocol):
    """Call only after the published candidate gate; reads all registered rows."""
    directory = Path(directory)
    arrays, identities = {}, {}
    for name, contract in protocol["new_dataset"]["files"].items():
        blob = (directory / name).read_bytes()
        if hashlib.md5(blob).hexdigest() != contract["expected_md5"]:
            raise ValueError("MNIST source-file identity mismatch: " + name)
        raw = gzip.decompress(blob)
        dimensions = len(contract["shape"])
        header = struct.unpack(">" + "I" * (1 + dimensions), raw[:4 * (1 + dimensions)])
        if header != (contract["idx_magic"], *contract["shape"]):
            raise ValueError("MNIST IDX header mismatch: " + name)
        expected_bytes = 4 * len(header) + math.prod(contract["shape"])
        if len(raw) != expected_bytes:
            raise ValueError("MNIST IDX byte length mismatch: " + name)
        arrays[name] = np.frombuffer(raw, np.uint8, offset=4 * len(header)).reshape(contract["shape"]).copy()
        identities[name] = {
            "compressed_bytes": len(blob), "compressed_sha256": hashlib.sha256(blob).hexdigest(),
            "decompressed_bytes": len(raw), "decompressed_sha256": hashlib.sha256(raw).hexdigest(),
            "registered_md5_verified": True,
        }
    images = arrays["t10k-images-idx3-ubyte.gz"]
    labels = arrays["t10k-labels-idx1-ubyte.gz"].astype(np.int64)
    if not np.isin(labels, np.arange(10)).all():
        raise ValueError("Unexpected MNIST digit labels")
    clean = area_average_28_to_8(images)
    ids = np.arange(10000, dtype=np.int64)
    observed, sigmas = corrupt_mnist(clean, ids)
    return {"x": observed, "target": clean, "label": labels, "id": ids}, {
        "raw_files": identities,
        "raw_image_identity": array_identity(images),
        "raw_duplicate_rows": duplicate_count(images),
        "resized_duplicate_rows": duplicate_count(clean),
        "arrays": {name: array_identity(value) for name, value in
                   (("x", observed), ("target", clean), ("label", labels), ("id", ids), ("noise_sigma", sigmas))},
    }


def fetch_mnist_files(directory, protocol):
    """Explicit download helper; caller must enforce the published freeze gate."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    receipts = {}
    for name, contract in protocol["new_dataset"]["files"].items():
        failures = []
        for base in (protocol["new_dataset"]["primary_base_url"], protocol["new_dataset"]["fallback_base_url"]):
            try:
                with urllib.request.urlopen(base + name, timeout=60) as response:
                    blob = response.read(4 * 1024 * 1024)
                if hashlib.md5(blob).hexdigest() != contract["expected_md5"]:
                    raise ValueError("Source digest mismatch")
                with (directory / name).open("xb") as handle:
                    handle.write(blob)
                receipts[name] = {"url": base + name, "bytes": len(blob),
                                  "sha256": hashlib.sha256(blob).hexdigest(), "prior_failures": failures}
                break
            except (OSError, ValueError) as error:
                failures.append({"url": base + name, "error": type(error).__name__ + ": " + str(error)})
        else:
            raise RuntimeError("All registered mirrors failed: " + json.dumps(failures))
    return receipts
