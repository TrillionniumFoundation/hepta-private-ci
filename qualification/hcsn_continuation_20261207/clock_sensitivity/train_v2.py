"""One hidden-seed shard of preregistered matched training/validation."""
import argparse
from pathlib import Path
import platform
import time

import numpy as np
import scipy

from directional_head import fit
from study_v2 import (ARMS, HERE, KEYS, PRIOR, PROFILES, SEEDS, TRAIN_POP,
                            VALIDATION_POP, check_protocol, encode, one_thread,
                            protocol_value, sha, write, validate_backend)
from robust_head import CONDITIONS, views


def train(seed, protocol, out):
    one_thread()
    check_protocol(protocol)
    if seed not in SEEDS:
        raise ValueError("predeclared hidden seed required")
    backend = validate_backend()
    out.mkdir(parents=True, exist_ok=False)
    write(out / "START.json", {"protocol_sha256": sha(protocol), "model_seed": seed,
                               "python": platform.python_version(), "numpy": np.__version__,
                               "scipy": scipy.__version__, "phase": "train_validation_only", "backend": backend})
    began = time.perf_counter()
    tables = np.load(HERE.parent / "frozen_tables.npz", allow_pickle=False)
    import json
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    original = np.load(PRIOR / "robustness_results/candidates.npz", allow_pickle=False)
    params = {k: original[f"{seed}__hidden__{k}"] for k in KEYS}
    datasets = {"train": views(TRAIN_POP, 256), "validation": views(VALIDATION_POP, 128)}
    arrays, candidates, rows, selection = {}, {}, [], []
    for split, dataset in datasets.items():
        for condition in CONDITIONS:
            x, y, _ = dataset[condition]
            arrays[f"{split}__{condition}__x"] = x
            arrays[f"{split}__{condition}__y"] = y
    for profile in PROFILES:
        for arm in ARMS:
            feature = {}
            for split, dataset in datasets.items():
                feature[split] = []
                for condition in CONDITIONS:
                    x, _, dt = dataset[condition]
                    value, metrics = encode(profile, arm, dt, params, x, tables, manifest)
                    feature[split].append(value)
                    rows.append({"split": split, "condition": condition, **metrics})
                feature[split] = np.asarray(feature[split])
                arrays[f"{profile}__{arm}__{split}"] = feature[split]
            result = fit(feature["train"], np.asarray([datasets["train"][c][1] for c in CONDITIONS]),
                         feature["validation"], np.asarray([datasets["validation"][c][1] for c in CONDITIONS]))
            for name in ("center", "scale", "grid_weights", "grid_validation_predictions"):
                candidates[f"{profile}__{arm}__{name}"] = result.pop(name)
            selection.append({"profile": profile, "arm": arm, **result})
        print(f"completed hidden seed {seed}, profile {profile}", flush=True)
    np.savez_compressed(out / "fit_arrays.npz", **arrays)
    np.savez_compressed(out / "candidates.npz", **candidates)
    write(out / "FIT.json", {"hidden_seed": seed, "rows": rows, "selection": selection,
                             "encoder_calls": len(rows), "head_fits": len(selection)*32,
                             "seconds": time.perf_counter()-began, "confirmation_accessed": False})
    write(out / "SEAL.json", {"protocol_sha256": sha(protocol),
                              "sha256": {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("protocol", "train"))
    parser.add_argument("--model-seed", type=int)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.phase == "protocol":
        args.protocol.parent.mkdir(parents=True, exist_ok=True)
        if args.protocol.exists():
            raise FileExistsError(args.protocol)
        write(args.protocol, protocol_value())
    elif args.output is None or args.model_seed is None:
        parser.error("training requires --model-seed and --output")
    else:
        train(args.model_seed, args.protocol, args.output)
