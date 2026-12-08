"""Labelled development updates only; future labels are not loaded here."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from online_rule import METHODS, ALPHA, OJA_RATE, INTERVAL, EPSILON, RANK, learn


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")


def run(args):
    began = time.perf_counter()
    if sha(args.features) != args.features_sha256:
        raise ValueError("complete_feature_payload_changed")
    partition = json.loads(args.partition.read_text())
    if partition["labelled_sha256"] != args.features_sha256 or partition["schema"] != "hepta.label-exposure-partition.v1":
        raise ValueError("label_partition_binding")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "models").mkdir()
    (args.output / "proposals").mkdir()
    start = {"schema": "hepta.online-readout-training.v1", "source_commit": args.source_commit,
             "source_sha256": {p.name: sha(p) for p in (HERE / "online_rule.py", Path(__file__), HERE / "LEARNING_PROTOCOL.md")},
             "features_sha256": args.features_sha256, "methods": METHODS, "rank": RANK,
             "full_features_sha256": partition["full_features_sha256"], "partition_sha256": sha(args.partition),
             "alpha": float(ALPHA), "oja_rate": OJA_RATE, "physical_interval_per_label": INTERVAL,
             "epsilon": EPSILON, "continuations": [920811, 920813], "future_labels_used": False,
             "runtime": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
             "thread_environment": {n: os.environ.get(n) for n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
             "authority": "UNANCHORED", "native_Dataset_provenance": False, "old_unknown_recomputed": False}
    write(args.output / "TRAINING_START.json", start)
    write(args.output / "INPUT_PARTITION.json", partition)
    ledger = []
    with np.load(args.features, allow_pickle=False) as features:
        models = sorted(n.removesuffix("__initial_weight") for n in features.files if n.endswith("__initial_weight"))
        if models != [f"{seed}__{arm}" for seed in (860201, 860203) for arm in ("hcsn", "ordinary_linear")]:
            raise ValueError("original_model_roster")
        for continuation in (920811, 920813):
            for model in models:
                x = features[f"{continuation}__{model}__x"].copy()
                y = features[f"{continuation}__{model}__y"].copy()
                for method in METHODS:
                    name = f"{continuation}__{model}__{method}"
                    write(args.output / "IN_PROGRESS.json", {"method": name, "completed_methods": len(ledger)})
                    value = learn(method, x, y, features[model + "__initial_weight"], features[model + "__initial_basis"],
                                  features[model + "__old_train_x"], features[model + "__old_train_y"])
                    proposals = value.pop("records")
                    stored = {n: value.pop(n) for n in ("weight", "basis", "fixed_basis", "prequential")}
                    stored.update(initial_weight=features[model + "__initial_weight"],
                                  scale=features[model + "__scale"], output_scale=features[model + "__output_scale"])
                    model_path = args.output / "models" / (name + ".npz")
                    np.savez_compressed(model_path, **stored)
                    proposal_path = args.output / "proposals" / (name + ".json")
                    write(proposal_path, proposals)
                    ledger.append({"name": name, "model": model, "continuation": continuation, "method": method,
                                   "model_sha256": sha(model_path), "proposal_sha256": sha(proposal_path),
                                   "maximum_residual_formula_error": max(r["current_residual_formula_error"] for r in proposals),
                                   "maximum_interference_formula_error": max(r["old_interference_formula_error"] for r in proposals), **value})
                    write(args.output / "TRAINING_LEDGER.json", ledger)
    summary = {"schema": "hepta.online-readout-training-result.v1", "source_commit": args.source_commit,
               "features_sha256": args.features_sha256, "models": ledger,
               "full_features_sha256": partition["full_features_sha256"],
               "label_updates_attempted": sum(r["cost"]["label_updates_attempted"] for r in ledger),
               "label_updates_accepted": sum(r["cost"]["label_updates_accepted"] for r in ledger),
               "qr_factorizations": sum(r["cost"]["qr_factorizations"] for r in ledger),
               "seconds": time.perf_counter() - began, "pid": os.getpid(),
               "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "new_encoder_steps": 0, "authority": "UNANCHORED", "hcsn_utility": "HOLD"}
    write(args.output / "TRAINING_SUMMARY.json", summary)
    write(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): sha(p)
          for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps({k: summary[k] for k in ("label_updates_attempted", "label_updates_accepted", "qr_factorizations", "seconds", "pid")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--features-sha256", required=True)
    parser.add_argument("--partition", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    run(parser.parse_args())
