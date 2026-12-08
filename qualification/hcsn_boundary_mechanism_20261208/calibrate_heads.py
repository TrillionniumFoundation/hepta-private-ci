"""Validation-only, convex scalar calibration for both sealed head families."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.special import logsumexp

from postfit_heads import splits
from replay_phase_numpy import features, linear


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def loss_derivative(logits, target, inverse_temperature):
    scaled = inverse_temperature * logits
    logz = logsumexp(scaled, axis=1)
    probabilities = np.exp(scaled - logz[:, None])
    expected = np.sum(probabilities * logits, axis=1)
    truth = logits[np.arange(len(target)), target]
    return (float(np.mean(logz - inverse_temperature * truth)),
            float(np.mean(expected - truth)),
            float(np.mean(np.sum(probabilities * (logits - expected[:, None]) ** 2, axis=1))))


def fit_scale(logits, target):
    if not np.isfinite(logits).all():
        raise ValueError("Non-finite validation logits")
    left, right = 1e-6, 100.0
    dl = loss_derivative(logits, target, left)[1]
    dr = loss_derivative(logits, target, right)[1]
    endpoint_signs = [dl, dr]
    if dl >= 0:
        right, reason = left, "lower_bound"
    elif dr <= 0:
        left, reason = right, "upper_bound"
    else:
        reason = "interior_derivative_root"
        for _ in range(64):
            middle = (left + right) / 2
            if loss_derivative(logits, target, middle)[1] < 0:
                left = middle
            else:
                right = middle
    scale = (left + right) / 2
    value, derivative, curvature = loss_derivative(logits, target, scale)
    if not np.isfinite([scale, value, derivative, curvature]).all() or curvature < 0:
        raise AssertionError("Invalid convex scalar solution")
    return {"inverse_temperature": scale, "reason": reason,
            "fixed_endpoint_derivatives": endpoint_signs,
            "final_interval": [left, right],
            "final_interval_derivatives": [loss_derivative(logits, target, left)[1],
                                           loss_derivative(logits, target, right)[1]],
            "validation_ce": value, "derivative": derivative, "curvature": curvature}


def main(root, data, output):
    began = time.perf_counter()
    output.mkdir(exist_ok=False)
    source = root / "results"
    postfit = root / "postfit_results"
    metadata = json.loads((source / "RESULT.json").read_text())
    chosen = json.loads((postfit / "CANDIDATES_SEAL.json").read_text())
    if sha(postfit / "candidates.npz") != chosen["candidates_sha256"]:
        raise ValueError("Post-fit candidates do not match their existing seal")
    prior_edits = json.loads((postfit / "RESULT.json").read_text())
    edit_costs = {(r["arm"], r["seed"]): r["fit_validation_feature_seconds"] +
                  r["all_four_solves_and_selection_seconds"] for r in prior_edits["records"]}
    choices = {(r["arm"], r["seed"]): r["candidate_index"] for r in chosen["records"]}
    models = np.load(source / "selected_models.npz", allow_pickle=False)
    candidates = np.load(postfit / "candidates.npz", allow_pickle=False)
    _, valid, test = splits(data, metadata)
    source_files = [Path(__file__), root / "CALIBRATION_PROTOCOL.md", root / "postfit_heads.py",
                    root / "replay_phase_numpy.py", source / "RESULT.json",
                    source / "selected_models.npz", source / "test_predictions.npz",
                    postfit / "CANDIDATES_SEAL.json", postfit / "candidates.npz",
                    postfit / "RESULT.json", postfit / "predictions.npz"]
    write(output / "SOURCE_SEAL.json", {"files": {str(p.relative_to(root)): sha(p) for p in source_files},
          "dataset_sha256": sha(data), "test_seen_before_followup": True})
    arrays = {"validation_target": valid[1]}
    records, retained = [], []
    for previous in metadata["architecture_results"]:
        arm, seed = previous["arm"], previous["seed"]
        prefix = f"s{seed}_{arm}"
        state = {k[len(prefix)+1:]: models[k].astype(float) for k in models.files if k.startswith(prefix + "_")}
        index = choices[arm, seed]
        weight = candidates[f"{prefix}_candidate{index}_weight"].astype(float)
        bias = candidates[f"{prefix}_candidate{index}_bias"].astype(float)
        started = time.perf_counter()
        feature = features(valid[0], state, arm)
        feature_seconds = time.perf_counter() - started
        bp_logits = linear(feature, state, "3" if arm == "mlp" else "head")
        mse_logits = feature @ weight.T + bias
        retained.append((prefix, state, weight, bias, arm))
        for family, logits in (("bp", bp_logits), ("mse", mse_logits)):
            started = time.perf_counter()
            fitted = fit_scale(logits, valid[1])
            fitted.update({"arm": arm, "seed": seed, "family": family,
                           "calibration_seconds": time.perf_counter() - started,
                           "shared_validation_feature_seconds": feature_seconds,
                           "raw_validation_ce": loss_derivative(logits, valid[1], 1)[0],
                           "validation_accuracy": float(np.mean(logits.argmax(1) == valid[1])),
                           "prior_mse_edit_seconds": edit_costs[arm, seed] if family == "mse" else 0,
                           "original_fit_selection_seconds": previous["fit_and_selection_seconds"]})
            records.append(fitted)
            arrays[prefix + "_" + family] = logits
    expected = {(arm, seed, family) for arm in ("phase", "leaky", "surrogate_lif", "transformer", "mlp")
                for seed in (812081, 812083, 812089) for family in ("bp", "mse")}
    if len(records) != 30 or {(r["arm"], r["seed"], r["family"]) for r in records} != expected:
        raise AssertionError("Calibration matrix is incomplete or contains duplicates")
    np.savez_compressed(output / "validation_logits.npz", **arrays)
    write(output / "CALIBRATION_SEAL.json", {"records": records,
          "source_seal_sha256": sha(output / "SOURCE_SEAL.json"),
          "validation_logits_sha256": sha(output / "validation_logits.npz"),
          "all_30_scales_sealed_before_new_test_scores": True})
    predictions = {"target": test[1]}
    for prefix, state, weight, bias, arm in retained:
        started = time.perf_counter()
        feature = features(test[0], state, arm)
        feature_seconds = time.perf_counter() - started
        logits_by_family = {"bp": linear(feature, state, "3" if arm == "mlp" else "head"),
                            "mse": feature @ weight.T + bias}
        for family, logits in logits_by_family.items():
            row = next(r for r in records if f"s{r['seed']}_{r['arm']}" == prefix and r["family"] == family)
            scaled = row["inverse_temperature"] * logits
            if not np.array_equal(logits.argmax(1), scaled.argmax(1)):
                raise AssertionError("Positive calibration changed argmax")
            predictions[prefix + "_" + family] = scaled
            row.update({"raw_test_ce": loss_derivative(logits, test[1], 1)[0],
                        "calibrated_test_ce": loss_derivative(logits, test[1], row["inverse_temperature"])[0],
                        "test_accuracy": float(np.mean(logits.argmax(1) == test[1])),
                        "changed_decisions": 0, "shared_test_feature_seconds": feature_seconds})
    np.savez_compressed(output / "test_predictions.npz", **predictions)
    result = {"records": records, "whole_seconds": time.perf_counter() - began,
              "cost_accounting": "Shared feature durations and original body training are reported in both family rows; count each only once per arm/seed when totaling this joint diagnostic. Prior MSE editing is an additional sunk cost only for the MSE family. Whole_seconds includes this diagnostic's feature extraction, calibration, scoring and serialization.",
              "calibration_seal_sha256": sha(output / "CALIBRATION_SEAL.json"),
              "predictions_sha256": sha(output / "test_predictions.npz"),
              "scope": "Adaptive scalar diagnostic; original hidden BP and MSE edit costs retained; no new independent test."}
    write(output / "RESULT.json", result)
    print(json.dumps({"completed": len(records), "whole_seconds": result["whole_seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("calibration_results"))
    args = parser.parse_args()
    main(Path(__file__).parent, args.data, args.output)
