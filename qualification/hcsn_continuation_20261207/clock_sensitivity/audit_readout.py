"""Audit every frozen head on every recorded view without selection or refit."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate_raw_norm import ARMS, EVAL_CONDITIONS, LABELS, POPS, PRIOR, SEEDS
from bounds import fp32_error_bound, paired_output_bound, real_head, stable_predict

PAIRS = (("id", "half_step"), ("half_step", "quarter_step"),
         ("quarter_step", "eighth_step"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def summarize(rows, fields, groups):
    result = []
    for key in dict.fromkeys(tuple(row[name] for name in groups) for row in rows):
        match = [row for row in rows if tuple(row[name] for name in groups) == key]
        item = dict(zip(groups, key))
        for field, reduction in fields.items():
            item[field] = float(reduction([row[field] for row in match]))
        result.append(item)
    return result


def audit(source, out):
    record = json.loads((source / "EVALUATION.json").read_text())
    if record["head_rows"] != 4536 or record["fit_performed"]:
        raise ValueError("complete frozen 4536-row experiment required")
    for name, digest in record["artifacts"].items():
        if sha(source / name) != digest:
            raise ValueError("changed source artifact: " + name)
    artifacts = HERE.parent / "raw_norm_repair/artifacts"
    paths = {label: artifacts / f"candidates_cap_{label}.npz" for label in LABELS[:-1]}
    paths["prior_ridge"] = PRIOR / "robustness_results/candidates.npz"
    start = json.loads((source / "START.json").read_text())
    if any(sha(path) != start["candidate_sha256"][label] for label, path in paths.items()):
        raise ValueError("head bytes do not match source evaluation")
    bundles = {label: np.load(path, allow_pickle=False) for label, path in paths.items()}
    original = {(r["population"], r["seed"], r["condition"], r["arm"], r["cap"]): r
                for r in record["rows"]}
    out.mkdir(parents=True, exist_ok=False)
    write(out / "PROTOCOL.json", {
        "source_evaluation_sha256": sha(source / "EVALUATION.json"),
        "source_start_sha256": sha(source / "START.json"),
        "source_sha256": {p.name: sha(p) for p in (Path(__file__), HERE / "bounds.py")},
        "profile": "FP32 stored features and heads; FP64 normalization/accumulation; FP32 output",
        "refit": False, "selection": False, "hidden_dynamics_changed": False,
        "timing_pairs": PAIRS, "bound_scope": "finite serialized affine head plus FP32 operation error",
        "exploratory_after_source_results_observed": True,
    })
    rows, timing = [], []
    max_mse_error, bound_failures, max_ratio = 0., 0, 0.
    for pop in POPS:
        for seed in SEEDS:
            saved = np.load(source / f"predictions_{pop}_{seed}.npz", allow_pickle=False)
            features, predictions, targets = (saved[k] for k in ("features", "predictions", "targets"))
            if features.shape != (7, 9, 512, 24) or predictions.shape != (7, 9, 6, 512):
                raise ValueError("unexpected archived shape")
            improved = np.empty_like(predictions)
            for ai, arm in enumerate(ARMS):
                for li, label in enumerate(LABELS):
                    bundle, key = bundles[label], f"{seed}_{arm}"
                    head = tuple(bundle[key + "__" + n] for n in ("weights", "center", "scale"))
                    for ci, condition in enumerate(EVAL_CONDITIONS):
                        feature, old, target = features[ci, ai], predictions[ci, ai, li], targets[ci]
                        stable = stable_predict(feature, *head)
                        reference = real_head(feature, *head)
                        bound = fp32_error_bound(feature, *head)
                        error = abs(old.astype(float) - reference)
                        ratio = np.divide(error, bound, out=np.zeros_like(error), where=bound > 0)
                        bound_failures += int(np.count_nonzero(error > bound + 1e-12))
                        max_ratio = max(max_ratio, float(ratio.max()))
                        mse = float(np.mean((old.astype(float) - target)**2))
                        old_row = original[(pop, seed, condition, arm, label)]
                        max_mse_error = max(max_mse_error, abs(mse - old_row["mse"]))
                        improved[ci, ai, li] = stable
                        rows.append({"population": pop, "seed": seed, "condition": condition,
                                     "arm": arm, "cap": label, "mse": mse,
                                     "stable_mse": float(np.mean((stable.astype(float)-target)**2)),
                                     "raw_norm": old_row["raw_norm"],
                                     "max_old_arithmetic_error": float(error.max()),
                                     "max_stable_arithmetic_error": float(abs(stable-reference).max()),
                                     "max_profile_difference": float(abs(stable.astype(float)-old).max()),
                                     "max_fp32_bound": float(bound.max())})
                    for coarse, fine in PAIRS:
                        ci, fi = EVAL_CONDITIONS.index(coarse), EVAL_CONDITIONS.index(fine)
                        state_term, arithmetic = paired_output_bound(features[ci, ai], features[fi, ai], *head)
                        delta = abs(predictions[ci, ai, li].astype(float)-predictions[fi, ai, li])
                        total = state_term + arithmetic
                        bound_failures += int(np.count_nonzero(delta > total + 1e-12))
                        timing.append({"population": pop, "seed": seed, "arm": arm, "cap": label,
                                       "pair": coarse + "->" + fine,
                                       "mean_feature_l2": float(np.linalg.norm(features[ci, ai].astype(float)
                                                                -features[fi, ai], axis=1).mean()),
                                       "mean_output_delta": float(delta.mean()),
                                       "max_output_delta": float(delta.max()),
                                       "max_stable_output_delta": float(abs(improved[ci, ai, li].astype(float)
                                                                            -improved[fi, ai, li]).max()),
                                       "max_state_bound": float(state_term.max()),
                                       "max_arithmetic_bound": float(arithmetic.max()),
                                       "max_total_bound": float(total.max())})
            np.savez_compressed(out / f"stable_predictions_{pop}_{seed}.npz", predictions=improved)
    if max_mse_error > 1e-14 or bound_failures:
        raise AssertionError((max_mse_error, bound_failures))
    summary = summarize(rows, {"mse": np.mean, "stable_mse": np.mean,
                              "raw_norm": np.max, "max_old_arithmetic_error": np.max,
                              "max_stable_arithmetic_error": np.max, "max_profile_difference": np.max,
                              "max_fp32_bound": np.max}, ("condition", "arm", "cap"))
    timing_summary = summarize(timing, {"mean_feature_l2": np.mean, "mean_output_delta": np.mean,
                                       "max_output_delta": np.max, "max_stable_output_delta": np.max,
                                       "max_state_bound": np.max, "max_arithmetic_bound": np.max,
                                       "max_total_bound": np.max}, ("arm", "cap", "pair"))
    write(out / "AUDIT.json", {"rows": rows, "timing": timing})
    write(out / "SUMMARY.json", {"summary": summary, "timing": timing_summary,
                                "head_rows": len(rows), "timing_rows": len(timing),
                                "source_mse_max_reconstruction_error": max_mse_error,
                                "fp32_bound_violations": bound_failures,
                                "largest_old_error_to_bound_ratio": max_ratio})
    write(out / "MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.source, args.output)
