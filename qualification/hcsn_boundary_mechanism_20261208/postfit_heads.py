"""Seal analytic FP32 head edits on every pre-existing PenDigits encoder."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from scipy.special import logsumexp

from replay_phase_numpy import features


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def splits(data, metadata):
    if sha(data) != metadata["dataset_sha256"]:
        raise ValueError("dataset hash mismatch")
    with zipfile.ZipFile(data) as archive:
        train, test = [np.loadtxt(io.BytesIO(archive.read(next(k for k in archive.namelist() if k.endswith(n)))),
                                  delimiter=",", dtype=np.float32) for n in ("pendigits.tra", "pendigits.tes")]
    rng = np.random.default_rng(812080)
    fit, valid = [], []
    for label in range(10):
        ix = np.flatnonzero(train[:, -1] == label); rng.shuffle(ix)
        split = int(.2 * len(ix)); valid.extend(ix[:split]); fit.extend(ix[split:])
    fit, valid = np.array(sorted(fit)), np.array(sorted(valid))
    for ix, name in ((fit, "train"), (valid, "validation")):
        if hashlib.sha256(ix.tobytes()).hexdigest() != metadata[name + "_split_sha256"]:
            raise ValueError("split mismatch")
    points = train[fit, :16].reshape(-1, 2)
    center, scale = points.mean(0), points.std(0)
    def convert(a):
        return ((a[:, :16].reshape(-1, 8, 2) - center) / scale).astype(np.float64), a[:, -1].astype(int)
    return convert(train[fit]), convert(train[valid]), convert(test)


def main(source, data, output):
    start = time.perf_counter()
    output.mkdir(exist_ok=False)
    metadata = json.loads((source / "RESULT.json").read_text())
    protocol = Path(__file__).with_name("POSTFIT_PROTOCOL.md")
    write(output / "SOURCE_SEAL.json", {"protocol_sha256": sha(protocol), "script_sha256": sha(Path(__file__)),
          "forward_sha256": sha(Path(__file__).with_name("replay_phase_numpy.py")),
          "models_sha256": sha(source / "selected_models.npz"), "dataset_sha256": sha(data)})
    train, valid, test = splits(data, metadata)
    states = np.load(source / "selected_models.npz", allow_pickle=False)
    arrays, records, selected = {}, [], []
    for prior in metadata["architecture_results"]:
        arm, seed = prior["arm"], prior["seed"]
        prefix = f"s{seed}_{arm}"
        state = {k[len(prefix)+1:]: states[k].astype(np.float64) for k in states.files if k.startswith(prefix + "_")}
        began = time.perf_counter()
        fit_feature, valid_feature = features(train[0], state, arm), features(valid[0], state, arm)
        feature_seconds = time.perf_counter() - began
        mean, sd = fit_feature.mean(0), np.maximum(fit_feature.std(0), 1e-7)
        x = np.column_stack([(fit_feature - mean) / sd, np.ones(len(fit_feature))])
        target, vt = np.eye(10)[train[1]], np.eye(10)[valid[1]]
        candidates = []
        began = time.perf_counter()
        for index, penalty in enumerate((1e-6, 1e-4, 1e-2, 1.0)):
            reg = np.eye(x.shape[1]) * np.sqrt(len(x) * penalty); reg[-1, -1] = 0
            w = np.linalg.lstsq(np.vstack([x, reg]), np.vstack([target, np.zeros((len(reg), 10))]), rcond=None)[0]
            raw = w[:-1] / sd[:, None]
            bias = w[-1] - mean @ raw
            weight32, bias32 = raw.T.astype(np.float32), bias.astype(np.float32)
            logits = valid_feature @ weight32.astype(float).T + bias32.astype(float)
            fp64 = valid_feature @ raw + bias
            arrays[f"{prefix}_candidate{index}_weight"] = weight32
            arrays[f"{prefix}_candidate{index}_bias"] = bias32
            arrays[f"{prefix}_candidate{index}_validation_logits"] = logits
            candidates.append({"lambda": penalty, "validation_mse": float(np.mean(np.sum((logits - vt) ** 2, 1))),
                               "serialized_logit_max_error": float(np.max(abs(logits-fp64))),
                               "raw_head_l2": float(np.linalg.norm(weight32.astype(float))),
                               "training_objective_fp64": float(np.mean(np.sum((x @ w-target) ** 2, 1)) + penalty*np.sum(w[:-1] ** 2))})
        selected_index = min(range(4), key=lambda i: candidates[i]["validation_mse"])
        selected.append((prefix, state, arm, selected_index))
        records.append({"arm": arm, "seed": seed, "candidate_index": selected_index,
                        "selected_lambda": candidates[selected_index]["lambda"], "candidates": candidates,
                        "fit_validation_feature_seconds": feature_seconds,
                        "all_four_solves_and_selection_seconds": time.perf_counter()-began,
                        "prior_body_and_head_training_seconds": prior["fit_and_selection_seconds"],
                        "prior_cuda_test_accuracy": prior["test_accuracy"]})
    np.savez_compressed(output / "candidates.npz", **arrays)
    write(output / "CANDIDATES_SEAL.json", {"source_seal_sha256": sha(output / "SOURCE_SEAL.json"),
          "candidates_sha256": sha(output / "candidates.npz"), "records": records,
          "all_candidates_saved_before_new_test_scores": True, "benchmark_test_was_seen_in_prior_experiment": True})
    predictions = {"target": test[1]}
    original = np.load(source / "test_predictions.npz", allow_pickle=False)
    for (prefix, state, arm, index), record in zip(selected, records, strict=True):
        began = time.perf_counter()
        feature = features(test[0], state, arm)
        record["test_feature_seconds"] = time.perf_counter() - began
        began = time.perf_counter()
        logits = feature @ arrays[f"{prefix}_candidate{index}_weight"].astype(float).T + arrays[f"{prefix}_candidate{index}_bias"].astype(float)
        record["test_head_seconds"] = time.perf_counter() - began
        predictions[prefix] = logits
        record.update({"test_accuracy": float(np.mean(logits.argmax(1) == test[1])),
                       "test_ce": float(np.mean(logsumexp(logits, axis=1) - logits[np.arange(len(test[1])), test[1]])),
                       "test_mse": float(np.mean(np.sum((logits - np.eye(10)[test[1]]) ** 2, 1))),
                       "changed_decisions": int(np.sum(logits.argmax(1) != original[prefix].argmax(1)))})
    np.savez_compressed(output / "predictions.npz", **predictions)
    write(output / "RESULT.json", {"records": records, "whole_seconds": time.perf_counter()-start,
          "candidate_seal_sha256": sha(output / "CANDIDATES_SEAL.json"), "predictions_sha256": sha(output / "predictions.npz"),
          "scope": "Post-fit affine edits only, all existing body-training cost retained; squared-error head objective differs from original CE."})
    print(json.dumps({"completed": len(records), "whole_seconds": time.perf_counter()-start}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).with_name("results"))
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("postfit_results"))
    args = parser.parse_args()
    main(args.source, args.data, args.output)
