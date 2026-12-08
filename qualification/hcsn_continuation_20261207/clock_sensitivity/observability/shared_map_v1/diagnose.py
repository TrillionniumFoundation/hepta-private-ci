"""Diagnose one shared linear map across three already revealed domains."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from diagnostic_math import error_record, projection

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
PINS = {
    "train": ("observability_train_controlled_v2/results", "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e"),
    "bases": ("learned_observation_basis_v1/results", "8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33"),
    "heads": ("learned_observation_heads_v1/results", "6a8a0d85ad0770006cf6c09f8388520d2d8e07075faa5ef9ede865db6a08b550"),
    "future1": ("learned_observation_fresh_future_v1/results", "1ac05c698d1ee55eec8bf553cfd45310ef7e9f9eb7e0cddfb88c5d224086e91d"),
    "future2": ("conditional_cv_readout_future_v1/results", "6ffee033d6d474f9068b5ef8e4fb3b6412e1c50f1d5068ac146d59f5debe9ca5"),
    "diagnostic": ("learned_observation_revealed_diagnostic_v1/results", "c70cc3a0a27fda8419324a2130c4b652e1538f70a000c401414b18baff38d8f9"),
}
SEEDS = (930823, 930827)
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
DTS = ("0.025", "0.0125")
DOMAINS = ("train", "future1", "future2")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as output:
        json.dump(value, output, indent=2, allow_nan=False)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def checked():
    roots = {}
    for label, (relative, expected) in PINS.items():
        root = BASE / relative
        if digest(root / "MANIFEST.json") != expected:
            raise ValueError("manifest_pin:" + label)
        for name, sha in json.loads((root / "MANIFEST.json").read_text()).items():
            p = root / name
            if not p.resolve().is_relative_to(root.resolve()) or digest(p) != sha:
                raise ValueError("complete_original_bytes:" + label + ":" + name)
        roots[label] = root
    return roots


class Arrays:
    def __init__(self, data, label, records):
        self.data, self.label, self.records, self.cache = data, label, records, {}

    def __getitem__(self, key):
        if key not in self.cache:
            start = time.perf_counter()
            value = self.data[key]
            self.cache[key] = value
            self.records.append({"archive": self.label, "key": key, "shape": list(value.shape),
                "bytes": value.nbytes, "seconds": time.perf_counter() - start})
        return self.cache[key]


def cross_record(a, b):
    value = 2 * np.mean((a * b).reshape(-1, 4), axis=0)
    return {"per_output": value.tolist(), "per_family": value.reshape(2, 2).mean(-1).tolist()}


def balance(total, first, second, cross):
    delta = np.asarray(total["per_output"]) - np.asarray(first["per_output"]) - np.asarray(second["per_output"]) - np.asarray(cross["per_output"])
    if abs(delta).max() > 2e-10 * (1 + max(total["per_output"])):
        raise ArithmeticError("decomposition_identity")
    return float(abs(delta).max())


def run(args, cost):
    start = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    roots = checked()
    prior = json.loads((roots["diagnostic"] / "RESULTS.json").read_text())
    files = {"train": ("train", "TRAIN.npz"), "bases": ("bases", "BASES.npz"),
        "heads": ("heads", "PCA_HEADS.npz"), "future1": ("future1", "PREDICTIONS.npz"),
        "future2": ("future2", "PREDICTIONS.npz"), "truth1": ("future1", "TARGETS.npz"),
        "truth2": ("future2", "TARGETS.npz"), "old_oracles": ("diagnostic", "DIAGNOSTIC_ARRAYS.npz")}
    reads, rows, saved = [], [], {}
    with ExitStack() as stack:
        data = {name: Arrays(stack.enter_context(np.load(roots[label] / file, allow_pickle=False)), name, reads)
            for name, (label, file) in files.items()}
        for seed in SEEDS:
            targets = {domain: data[label][f"{seed}__target_10"] for domain, label in
                (("train", "train"), ("future1", "truth1"), ("future2", "truth2"))}
            for model in MODELS:
                prefix = f"{seed}__{model}"
                scale = data["heads"][prefix + "__output_scale"]
                y = np.asarray([np.broadcast_to(targets[domain] / scale, (2, 64, 4, 4)) for domain in DOMAINS])
                for arm in ("pca", "aligned"):
                    x = np.asarray([data["bases"][prefix + "__feature"] if domain == "train" and arm == "pca" else
                        np.asarray([data[domain][prefix + f"__{dt}__{arm}"] for dt in DTS]) for domain in DOMAINS])
                    old = [data["old_oracles"][prefix + "__" + domain + "__" + arm + "__oracle"] for domain in ("train", "future")]
                    reused = [next(r["projection"] for r in prior["spans"] if r["seed"] == seed and
                        r["model"] == model and r["domain"] == domain and r["arm"] == arm) for domain in ("train", "future")]
                    cost["attempted_target_svd"] += 1
                    fresh, record = projection(x[2], y[2])
                    cost["completed_target_svd"] += 1
                    cost["target_scalar_equations"] += y[2].size
                    cost["svd_seconds"] += record["seconds"]
                    cost["attempted_target_svd"] += 1
                    shared, common = projection(x, y)
                    cost["completed_target_svd"] += 1
                    cost["target_scalar_equations"] += y.size
                    cost["svd_seconds"] += common["seconds"]
                    independent = np.asarray(old + [fresh])
                    ind_error, common_error, difference = y - independent, y - shared, independent - shared
                    first, total, gap = error_record(ind_error), error_record(common_error), error_record(difference)
                    cross = cross_record(ind_error, difference)
                    key = prefix + "__" + arm
                    saved[key + "__shared_oracle"] = shared
                    saved[key + "__independent_oracles"] = independent
                    saved[key + "__compatibility_difference"] = difference
                    row = {"seed": seed, "model": model, "arm": arm,
                        "independent_projection": reused + [record], "shared_projection": common,
                        "independent_residual": first, "shared_residual": total, "compatibility_squared": gap,
                        "compatibility_delta_per_output": (np.asarray(total["per_output"]) - first["per_output"]).tolist(),
                        "twice_cross": cross, "identity_linf": balance(total, first, gap, cross),
                        "per_domain": [{"domain": domain, "independent": error_record(ind_error[i]),
                            "shared": error_record(common_error[i]), "difference": error_record(difference[i]),
                            "twice_cross": cross_record(ind_error[i], difference[i])} for i, domain in enumerate(DOMAINS)]}
                    if arm == "pca":
                        g = np.asarray([data["heads"][prefix + "__train_prediction"]] + [
                            np.asarray([data[domain][prefix + f"__{dt}__pca_prediction"] for dt in DTS]) / scale
                            for domain in ("future1", "future2")])
                        observed, remainder = error_record(y - g), error_record(shared - g)
                        head_cross = cross_record(common_error, shared - g)
                        row["original_fixed_head"] = {"total": observed, "shared_readout_remainder": remainder,
                            "twice_cross": head_cross, "identity_linf": balance(observed, total, remainder, head_cross),
                            "per_domain": [error_record(y[i] - g[i]) for i in range(3)]}
                    rows.append(row)
    if cost["completed_target_svd"] != 32 or cost["target_scalar_equations"] != 131072 or len(rows) != 16:
        raise ValueError("complete_predeclared_roster")
    checked()
    np.savez_compressed(args.output / "DIAGNOSTIC_ARRAYS.npz", **saved)
    result = {"schema": "hepta.revealed-shared-map-diagnostic.v1", "rows": rows, "cost": cost,
        "array_reads": reads, "reused_target_oracles": 32, "new_predictive_candidates": 0,
        "new_teacher_calls": 0, "new_encoder_steps": 0, "new_prediction_passes": 0,
        "all_target_projections_are_revealed_data_diagnostics": True, "new_generalization_claim": False,
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "source_commit": args.source_commit, "source_pins": PINS, "pid": os.getpid(),
        "python": sys.version, "numpy": np.__version__, "seconds": time.perf_counter() - start,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"cost": cost, "seconds": result["seconds"], "pid": os.getpid(),
        "rows": [{k: r[k] for k in ("seed", "model", "arm", "independent_residual", "shared_residual")} for r in rows]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    cost = {"attempted_target_svd": 0, "completed_target_svd": 0, "target_scalar_equations": 0, "svd_seconds": 0.0}
    try:
        run(args, cost)
    except BaseException as error:
        if args.output.exists():
            write(args.output / "FAILURE_COST.json", {"error": repr(error), "cost": cost,
                "new_encoder_steps": 0, "new_predictive_candidates": 0, "pid": os.getpid()})
        raise

