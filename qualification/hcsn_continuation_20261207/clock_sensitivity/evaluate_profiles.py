"""Freeze all six fitted shards, then evaluate all profiles without selection."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from directional_head import predict
from study_profiles import (ARMS, CONFIRMATION_POPS, HERE, KEYS, PRIOR, PROFILES,
                            SEEDS, check_protocol, encode, one_thread, sha, write)
from robust_head import EVAL_CONDITIONS, views
from run_attribution import normalize, predict as original_predict


def checked_fit(path, protocol):
    seal = json.loads((path / "SEAL.json").read_text())
    if seal["protocol_sha256"] != sha(protocol):
        raise ValueError("fit protocol mismatch")
    for name, digest in seal["sha256"].items():
        if sha(path / name) != digest:
            raise ValueError("changed training artifact: " + name)
    return sha(path / "SEAL.json")


def freeze(training, protocol, path):
    check_protocol(protocol)
    if path.exists():
        raise FileExistsError(path)
    digests = {str(seed): checked_fit(training / f"seed_{seed}", protocol) for seed in SEEDS}
    write(path, {"protocol_sha256": sha(protocol), "fit_seals": digests,
                 "confirmation_populations": CONFIRMATION_POPS,
                 "candidate_selection_complete": True, "holdout_generation_after_freeze_required": True})


def evaluate(seed, training, protocol, global_seal, out):
    one_thread()
    check_protocol(protocol)
    frozen = json.loads(global_seal.read_text())
    if set(frozen["fit_seals"]) != set(map(str, SEEDS)) or frozen["protocol_sha256"] != sha(protocol):
        raise ValueError("complete six-seed freeze required")
    candidate = training / f"seed_{seed}"
    if checked_fit(candidate, protocol) != frozen["fit_seals"][str(seed)]:
        raise ValueError("candidate differs from global freeze")
    fitted = json.loads((candidate / "FIT.json").read_text())
    choices = {(r["profile"], r["arm"]): r for r in fitted["selection"]}
    bundle = np.load(candidate / "candidates.npz", allow_pickle=False)
    original = np.load(PRIOR / "robustness_results/candidates.npz", allow_pickle=False)
    capped = np.load(HERE.parent / "raw_norm_repair/artifacts/candidates_cap_1000.npz", allow_pickle=False)
    params = {k: original[f"{seed}__hidden__{k}"] for k in KEYS}
    tables = np.load(HERE.parent / "frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    out.mkdir(parents=True, exist_ok=False)
    write(out / "START.json", {"protocol_sha256": sha(protocol), "global_seal_sha256": sha(global_seal),
                               "model_seed": seed, "fit_or_selection_performed": False})
    began, rows, encoder = time.perf_counter(), [], []
    for pop in CONFIRMATION_POPS:
        dataset = views(pop, 512, include_eighth=True)
        all_features, all_predictions, old_predictions = [], [], []
        targets = np.asarray([dataset[c][1] for c in EVAL_CONDITIONS])
        for profile in PROFILES:
            per_features, per_predictions = [], []
            for ci, condition in enumerate(EVAL_CONDITIONS):
                x, target, dt = dataset[condition]
                view_features, view_predictions, baseline = [], [], []
                for arm in ARMS:
                    feature, metrics = encode(profile, arm, dt, params, x, tables, manifest)
                    encoder.append({"population": pop, "condition": condition, **metrics})
                    view_features.append(feature)
                    prefix = f"{profile}__{arm}__"
                    center, scale = (bundle[prefix+n] for n in ("center", "scale"))
                    predictions = []
                    for kind in ("ordinary", "stable"):
                        weights = bundle[prefix+"grid_weights"][choices[(profile, arm)][kind+"_index"]]
                        value = predict(feature, weights, center, scale)
                        predictions.append(value)
                        mse, zero = float(np.mean((value-target)**2)), float(np.mean(target**2))
                        rows.append({"population": pop, "model_seed": seed, "condition": condition,
                                     "arm": arm, "profile": profile, "head": kind,
                                     "mse": mse, "zero_mse": zero, "nmse": mse/zero,
                                     "prediction_variance": float(np.var(value)),
                                     "target_variance": float(np.var(target)),
                                     "raw_weight_norm": float(np.linalg.norm(weights[:-1]/scale))})
                    view_predictions.append(predictions)
                    if profile == "legacy32":
                        old = []
                        for label, archived in (("prior_ridge", original), ("cap1000", capped)):
                            head = [archived[f"{seed}_{arm}__{n}"] for n in ("weights", "center", "scale")]
                            value = original_predict(normalize(feature.astype(np.float32), head[1], head[2]), head[0])
                            old.append(value)
                            mse, zero = float(np.mean((value.astype(float)-target)**2)), float(np.mean(target**2))
                            rows.append({"population": pop, "model_seed": seed, "condition": condition,
                                         "arm": arm, "profile": "archived_legacy32", "head": label,
                                         "mse": mse, "zero_mse": zero, "nmse": mse/zero,
                                         "prediction_variance": float(np.var(value.astype(float))),
                                         "target_variance": float(np.var(target))})
                        baseline.append(old)
                per_features.append(view_features)
                per_predictions.append(view_predictions)
                if profile == "legacy32":
                    old_predictions.append(baseline)
            all_features.append(per_features)
            all_predictions.append(per_predictions)
        np.savez_compressed(out / f"population_{pop}.npz",
                            **{c+"__"+k: dataset[c][i] for c in EVAL_CONDITIONS[:4]
                               for i, k in enumerate(("x", "y"))})
        np.savez_compressed(out / f"predictions_{pop}.npz", features=np.asarray(all_features),
                            predictions=np.asarray(all_predictions), archived_predictions=np.asarray(old_predictions),
                            targets=targets)
        print(f"evaluated hidden seed {seed}, population {pop}", flush=True)
    write(out / "EVALUATION.json", {"rows": rows, "encoder_rows": encoder,
                                    "encoder_calls": len(encoder), "head_rows": len(rows),
                                    "seconds": time.perf_counter()-began,
                                    "fit_performed": False, "selection_performed": False})
    write(out / "MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("freeze", "evaluate"))
    parser.add_argument("--training", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--global-seal", type=Path, required=True)
    parser.add_argument("--model-seed", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.phase == "freeze":
        freeze(args.training, args.protocol, args.global_seal)
    elif args.model_seed not in SEEDS or args.output is None:
        parser.error("evaluation needs a declared --model-seed and --output")
    else:
        evaluate(args.model_seed, args.training, args.protocol, args.global_seal, args.output)
