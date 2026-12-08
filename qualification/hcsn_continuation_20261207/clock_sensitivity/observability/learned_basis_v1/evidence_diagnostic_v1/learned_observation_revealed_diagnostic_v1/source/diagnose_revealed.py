"""Explain fixed PCA outcomes by reusing TRAIN oracles and projecting revealed future."""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagnostic_math import decomposition, error_record, feature_shift, input_summary, projection, target_summary

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
PINS = {
    "train": ("observability_train_controlled_v2/results", "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"),
    "old_heads": ("observability_analysis_v1/heads", "95dfff48f3881f06302a7fa06479f962335148212f6e100a50f0bd24bd595e1b"),
    "old_oracle": ("observability_analysis_v1/diagnostic", "5fb385386c001d080a12935503925c6767712c4dadb0c7d2538c2a464dd47fec"),
    "bases": ("learned_observation_basis_v1/results", "8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33"),
    "heads": ("learned_observation_heads_v1/results", "6a8a0d85ad0770006cf6c09f8388520d2d8e07075faa5ef9ede865db6a08b550"),
    "future": ("learned_observation_fresh_future_v1/results", "1ac05c698d1ee55eec8bf553cfd45310ef7e9f9eb7e0cddfb88c5d224086e91d"),
}
EVENT_SOURCE = BASE / "learned_observation_fresh_future_v1/source/qualification/hcsn_continuation_20261207/clock_sensitivity/event_continuation/event_stream.py"
EVENT_SHA = "58f006184bca47da99dd1f7be0cae0ba39be1975344d9e613093ed9779d296ac"
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
SEEDS = (930823, 930827)
DTS = ("0.025", "0.0125")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as output:
        json.dump(value, output, indent=2, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def pinned():
    folders, manifests = {}, {}
    for name, (relative, sha) in PINS.items():
        folder = BASE / relative
        if digest(folder / "MANIFEST.json") != sha:
            raise ValueError("manifest_pin:" + name)
        manifest = json.loads((folder / "MANIFEST.json").read_text())
        for file, expected in manifest.items():
            path = folder / file
            if not path.resolve().is_relative_to(folder.resolve()) or digest(path) != expected:
                raise ValueError("complete_original_bytes:" + name + ":" + file)
        folders[name], manifests[name] = folder, manifest
    if digest(EVENT_SOURCE) != EVENT_SHA:
        raise ValueError("original_event_ABI")
    return folders, manifests


class Arrays:
    def __init__(self, archive, records, label):
        self.archive, self.records, self.label, self.cache = archive, records, label, {}

    def __getitem__(self, key):
        if key not in self.cache:
            began = time.perf_counter()
            value = self.archive[key]
            self.cache[key] = value
            self.records.append({"archive": self.label, "array": key, "bytes": value.nbytes,
                "shape": list(value.shape), "seconds": time.perf_counter() - began})
        return self.cache[key]


def run(args, progress):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    folders, manifests = pinned()
    spec = importlib.util.spec_from_file_location("pca_readonly_event_abi", EVENT_SOURCE)
    event = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = event
    spec.loader.exec_module(event)
    original = json.loads((folders["future"] / "RESULTS.json").read_text())
    old_record = json.loads((folders["old_oracle"] / "RESULTS.json").read_text())["rows"]
    pca_record = json.loads((folders["heads"] / "RESULTS.json").read_text())["target_informed_diagnostics"]
    rows, spans, shifts, streams, saved, reads, frozen = [], [], [], [], {}, [], []
    files = {"train": ("train", "TRAIN.npz"), "old": ("old_heads", "HEADS.npz"),
        "old_oracle": ("old_oracle", "PROJECTIONS.npz"), "bases": ("bases", "BASES.npz"),
        "heads": ("heads", "PCA_HEADS.npz"), "future": ("future", "PREDICTIONS.npz"),
        "truth": ("future", "TARGETS.npz")}
    with ExitStack() as stack:
        data = {key: Arrays(stack.enter_context(np.load(folders[folder] / file, allow_pickle=False)), reads, key)
                for key, (folder, file) in files.items()}
        for seed, suffix in zip(SEEDS, (940901, 940903)):
            input_name = f"FRESH-{seed}-{suffix}.events"
            stream = event.EventStreamV1.from_bytes((folders["future"] / input_name).read_bytes(), manifests["future"][input_name])
            raw = stream.raw()
            targets = {"train": data["train"][f"{seed}__target_10"], "future": data["truth"][f"{seed}__target_10"]}
            streams.append({"seed": seed, "suffix_seed": suffix, "input_sha256": manifests["future"][input_name],
                "train": {"input": input_summary(raw[:, 40:104]), "target": target_summary(targets["train"])},
                "future": {"input": input_summary(raw[:, 104:168]), "target": target_summary(targets["future"])}})
            for model in MODELS:
                prefix = f"{seed}__{model}"
                scale = data["old"][prefix + "__output_scale"]
                if not np.array_equal(scale, data["heads"][prefix + "__output_scale"]):
                    raise ValueError("same_original_output_scale")
                frozen_result = next(r for r in original["rows"] if r["seed"] == seed and r["model"] == model)
                features = {}
                for domain in ("train", "future"):
                    y = np.broadcast_to(targets[domain] / scale, (2, 64, 4, 4)).copy()
                    prior = np.asarray([data[domain][prefix + f"__{dt}__frozen_prediction"] for dt in DTS]) / scale
                    prior_mse = np.mean((y - prior) ** 2, axis=(1, 2))
                    if domain == "future" and abs(prior_mse - frozen_result["scores"]["frozen"]["per_view_output_mse"]).max() > 2e-14 * (1 + abs(prior_mse).max()):
                        raise ArithmeticError("original_frozen_once_evaluation_mismatch")
                    frozen.append({"seed": seed, "model": model, "domain": domain,
                        "total": error_record(y - prior), "per_view_output_mse": prior_mse.tolist()})
                    for arm in ("legacy", "fixed", "pca", "aligned"):
                        feature = data["bases"][prefix + "__feature"] if domain == "train" and arm == "pca" else np.asarray([
                            data[domain][prefix + f"__{dt}__{arm}"] for dt in DTS])
                        features[domain, arm] = feature
                        if domain == "train":
                            if arm == "pca":
                                oracle = data["heads"][prefix + "__target_projection"].reshape(y.shape)
                                record = next(r for r in pca_record if r["seed"] == seed and r["model"] == model)
                            else:
                                oracle = data["old_oracle"][prefix + f"__joint__{arm}__prediction"].reshape(y.shape)
                                record = next(r for r in old_record if r["seed"] == seed and r["model"] == model and r["view"] == "joint" and r["representation"] == arm)
                            record = {**record, "new_svd_seconds": 0, "reused_original_oracle": True}
                        else:
                            oracle, record = projection(feature, y)
                            progress["new_target_informed_svd"] += 1
                            progress["new_svd_seconds"] += record["seconds"]
                        name = prefix + "__" + domain + "__" + arm
                        saved[name + "__oracle"] = oracle
                        spans.append({"seed": seed, "model": model, "domain": domain, "arm": arm,
                            "projection": record, "residual": error_record(y - oracle)})
                        if arm == "aligned":
                            continue
                        if domain == "train":
                            prediction = data["heads"][prefix + "__train_prediction"] if arm == "pca" else data["old"][prefix + f"__{arm}__train_prediction"]
                        else:
                            prediction = np.asarray([data["future"][prefix + f"__{dt}__{arm}_prediction"] for dt in DTS]) / scale
                        record, residual, remainder = decomposition(y, prediction, oracle)
                        if domain == "future":
                            expected = np.asarray(frozen_result["scores"][arm]["per_view_output_mse"])
                            if abs(np.asarray(record["per_view_output_mse"]) - expected).max() > 2e-14 * (1 + abs(expected).max()):
                                raise ArithmeticError("original_once_evaluation_mismatch")
                        saved[name + "__representation_residual"], saved[name + "__readout_remainder"] = residual, remainder
                        rows.append({"seed": seed, "model": model, "domain": domain, "arm": arm, **record})
                        progress["decompositions"] += 1
                for arm in ("legacy", "fixed", "pca", "aligned"):
                    shifts.append({"seed": seed, "model": model, "arm": arm,
                        **feature_shift(features["train", arm], features["future", arm])})
    if progress["new_target_informed_svd"] != 32 or progress["decompositions"] != 48:
        raise ValueError("complete_fixed_roster")
    pinned()
    np.savez_compressed(args.output / "DIAGNOSTIC_ARRAYS.npz", **saved)
    result = {"schema": "hepta.revealed-pca-readonly-error-decomposition.v1", "rows": rows,
        "spans": spans, "feature_shifts": shifts, "streams": streams, "array_reads": reads,
        "original_frozen_comparisons": frozen,
        "cost": progress, "new_predictive_candidates": 0, "new_predictive_head_fits": 0,
        "new_encoder_steps": 0, "new_teacher_calls": 0, "new_future_prediction_passes": 0,
        "reused_TRAIN_oracles": 32, "diagnostic_is_target_informed": True,
        "confirmed_new_future_generalization": False, "adoption": "HOLD", "authority": "UNANCHORED",
        "retention": "NOT_ASSESSED", "old_clock_observed": 5, "old_clock_unknown": 1,
        "original_unknown_execution_cost": "UNKNOWN", "source_commit": args.source_commit,
        "source_pins": PINS, "pid": os.getpid(), "python": sys.version, "numpy": np.__version__,
        "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"cost": progress, "seconds": result["seconds"], "pid": os.getpid(),
        "future": [{"seed": r["seed"], "model": r["model"], "arm": r["arm"],
            "total": r["total"]["per_family"], "representation": r["representation"]["per_family"],
            "readout_remainder": r["readout_remainder"]["per_family"]} for r in rows if r["domain"] == "future"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    progress = {"new_target_informed_svd": 0, "new_svd_seconds": 0.0, "decompositions": 0}
    try:
        run(args, progress)
    except BaseException as error:
        if args.output.exists():
            write(args.output / "FAILURE_COST.json", {"error": repr(error), "cost": progress,
                "new_encoder_steps": 0, "new_predictive_candidates": 0, "pid": os.getpid()})
        raise
