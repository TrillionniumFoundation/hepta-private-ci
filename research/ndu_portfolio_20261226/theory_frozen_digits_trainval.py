"""Read-only train/validation diagnosis of already frozen policies; no fitting."""

import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT / "frozen_digits_entropic"
sys.path.insert(0, str(PREVIOUS))
import canonical_generator as canonical
from experiment_io import SEEDS
from experiment_io import load_npz
from experiment_io import load_split
from experiment_io import prepare_policy
from experiment_io import summary_metrics
from experiment_io import write_json


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (180, 200))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    registration = json.loads((PREVIOUS / "PRE_REGISTRATION.json").read_text())
    for name, expected in registration["source_files"].items():
        if sha(PREVIOUS / name) != expected:
            raise ValueError("Original frozen source changed: " + name)
    receipt = args.inputs / "RESTORE_RECEIPT.json"
    if sha(receipt) != registration["restored_input_receipt_sha256"]:
        raise ValueError("Original input identity changed")
    for name, expected in json.loads(receipt.read_text())["members"].items():
        if sha(args.inputs / name) != expected["sha256"]:
            raise ValueError("Original data/member changed: " + name)
    policy_path = PREVIOUS / "run_01/selected_policies.json"
    selection_seal = json.loads((PREVIOUS / "run_01/SELECTION_SEAL.json").read_text())
    if sha(policy_path) != selection_seal["selected_policies_sha256"]:
        raise ValueError("Original policy selection changed")
    selection = json.loads(policy_path.read_text())
    write_json(args.output / "SOURCE.json", {
        "diagnostic_source_sha256": sha(Path(__file__)),
        "original_registration_sha256": sha(PREVIOUS / "PRE_REGISTRATION.json"),
        "selected_policies_sha256": sha(policy_path), "restore_receipt_sha256": sha(receipt),
        "inputs_used": "Original train and validation arrays only; no evaluation arrays parsed",
        "scope": "Post-run_01 diagnosis, no new fit, hyperparameter change or holdout claim"})
    model, _ = canonical.load_pinned(args.inputs)
    populations = {"train1078": load_npz(args.inputs / "old_bundle/data/train.npz"),
                   "validation359": load_split(args.inputs, "validation")}
    summaries = {}
    for seed in SEEDS:
        weights = model.load_weights(args.inputs / "old_bundle/run/training" / ("seed_" + str(seed)) / "joint.npz")
        chosen = selection[str(seed)]
        specs = [("static_" + (route or "STOP"), {"route": route}) for route in canonical.ROUTES]
        specs += [("run01_risk_dynamic", {"policy": prepare_policy(chosen["policy"])}),
                  ("original_RN_dynamic", {"policy": prepare_policy(chosen["original_RN_policy"])})]
        summaries[str(seed)] = {}
        for name, data in populations.items():
            chunks = {strategy: [] for strategy, _ in specs}
            for first in range(0, len(data["id"]), 64):
                last = first + 64
                tree = canonical.build_tree(model, weights, data["x"][first:last])
                rewards = model.quality(tree, data["target"][first:last], data["label"][first:last])
                for strategy, spec in specs:
                    chunks[strategy].append(canonical.score(tree, rewards, **spec))
            metrics = {strategy: {key: np.concatenate([chunk[key] for chunk in parts]) for key in parts[0]}
                       for strategy, parts in chunks.items()}
            np.savez_compressed(args.output / f"{name}_seed{seed}.npz", id=data["id"],
                                **{key: np.stack([metrics[strategy][key] for strategy, _ in specs])
                                   for key in metrics[specs[0][0]]})
            summaries[str(seed)][name] = {strategy: summary_metrics(metric) for strategy, metric in metrics.items()}
            print(seed, name, "complete", flush=True)
            write_json(args.output / "progress.json", summaries)
    write_json(args.output / "SUMMARY.json", {
        "complete": True, "eta": 2.0, "strategies": [name for name, _ in specs],
        "axes": "strategy,row; route_mass additionally STOP,T,TI,I,IT", "seeds": summaries,
        "work": canonical.WORK, "wall_seconds": time.monotonic() - started,
        "cpu_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
        "maximum_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "interpretation": "Train is in-sample for the base generator and fitted heads; validation was already used for candidate selection; these are diagnostic values, not independent performance evidence"})
    write_json(args.output / "FILE_MANIFEST.json", {path.name: {"bytes": path.stat().st_size, "sha256": sha(path)}
                                                  for path in sorted(args.output.iterdir()) if path.is_file()})


if __name__ == "__main__":
    main()
