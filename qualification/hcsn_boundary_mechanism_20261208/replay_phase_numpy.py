"""Independent NumPy forward replay of all 15 sealed CUDA-trained models.

Uses the original UCI bytes and split hashes. This is an independent forward
implementation, not bitwise Rust/PyTorch equivalence or a retraining run.
"""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

import numpy as np
from scipy.special import expit, logsumexp


def sha(value):
    return hashlib.sha256(value).hexdigest()


def dataset(path, result):
    raw = path.read_bytes()
    if sha(raw) != result["dataset_sha256"]:
        raise ValueError("UCI archive hash differs from the cloud run")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        arrays = [np.loadtxt(io.BytesIO(archive.read(next(k for k in archive.namelist() if k.endswith(name)))),
                             delimiter=",", dtype=np.float32) for name in ("pendigits.tra", "pendigits.tes")]
    train, test = arrays
    rng = np.random.default_rng(812080)
    fit, valid = [], []
    for label in range(10):
        indices = np.flatnonzero(train[:, -1] == label)
        rng.shuffle(indices)
        count = int(len(indices) * .2)
        valid.extend(indices[:count]); fit.extend(indices[count:])
    fit, valid = np.array(sorted(fit)), np.array(sorted(valid))
    if sha(fit.tobytes()) != result["train_split_sha256"] or sha(valid.tobytes()) != result["validation_split_sha256"]:
        raise ValueError("fit/validation membership differs")
    points = train[fit, :16].reshape(-1, 2)
    mean, scale = points.mean(0), points.std(0)
    return ((train[fit, :16].reshape(-1, 8, 2) - mean) / scale,
            (test[:, :16].reshape(-1, 8, 2) - mean) / scale, test[:, -1].astype(int))


def linear(x, state, key):
    return x @ state[key + ".weight"].T + state[key + ".bias"]


def cell_features(x, state, arm):
    location = expit(linear(x, state, "embedding")) * 1024
    ix = np.minimum(location.astype(int), 1023)
    fraction = location - ix
    table = state["table"]
    pair = table[ix] + fraction[..., None] * (table[ix + 1] - table[ix])
    gain = np.logaddexp(0, state["gains"])
    drive = .15 + 1.7 * expit(gain[1] * pair[..., 1] - gain[0] * pair[..., 0])
    v, z = np.zeros((len(x), 24)), np.zeros((len(x), 24))
    outputs = []
    decay = math.exp(-.2)
    for t in range(8):
        d = drive[:, t]
        if arm == "leaky":
            z = decay * z + 2 * (1 - decay) * d
            value = z
        else:
            free = d + (v - d) * decay
            hit = free >= .5
            if arm == "surrogate_lif":
                v = np.where(hit, 0, free)
                z = decay * z + hit
                value = z
            else:
                remaining = np.zeros_like(v)
                remaining[hit] = .2 - np.log((d[hit] - v[hit]) / (d[hit] - .5))
                v = np.where(hit, -d * np.expm1(-remaining), free)
                z = decay * z + np.where(hit, np.exp(-remaining), 0)
                phase = np.clip(2 * v, 0, 1)
                bump = np.exp(4 - 1 / np.maximum(phase * (1 - phase), 1e-7))
                value = z + phase + .2 * bump
        outputs.append(value)
    sequence = np.stack(outputs, axis=1)
    return np.concatenate([sequence.mean(1), sequence[:, -1]], axis=1)


def norm(x, state, name):
    centered = x - x.mean(-1, keepdims=True)
    return centered / np.sqrt(np.mean(centered ** 2, -1, keepdims=True) + 1e-5) * state[name + ".weight"] + state[name + ".bias"]


def transformer_features(x, state):
    h = linear(x, state, "embedding") + state["position"]
    qkv = h @ state["layer.self_attn.in_proj_weight"].T + state["layer.self_attn.in_proj_bias"]
    q, k, v = [a.reshape(len(x), 8, 2, 4).transpose(0, 2, 1, 3) for a in np.split(qkv, 3, -1)]
    score = q @ k.swapaxes(-1, -2) / 2
    attention = np.exp(score - logsumexp(score, axis=-1, keepdims=True))
    result = (attention @ v).transpose(0, 2, 1, 3).reshape(len(x), 8, 8)
    h = norm(h + linear(result, state, "layer.self_attn.out_proj"), state, "layer.norm1")
    ff = linear(np.maximum(linear(h, state, "layer.linear1"), 0), state, "layer.linear2")
    h = norm(h + ff, state, "layer.norm2")
    return np.concatenate([h.mean(1), h[:, -1]], axis=1)


def features(x, state, arm):
    if arm == "transformer":
        return transformer_features(x, state)
    if arm == "mlp":
        return np.tanh(linear(x.reshape(len(x), 16), state, "1"))
    return cell_features(x, state, arm)


def main(directory, data_path):
    result = json.loads((directory / "RESULT.json").read_text())
    train, test, target = dataset(data_path, result)
    states = np.load(directory / "selected_models.npz", allow_pickle=False)
    predictions = np.load(directory / "test_predictions.npz", allow_pickle=False)
    if not np.array_equal(predictions["target"], target):
        raise AssertionError("official test targets differ")
    rows = []
    for record in result["architecture_results"]:
        arm, seed = record["arm"], record["seed"]
        prefix = f"s{seed}_{arm}_"
        state = {k[len(prefix):]: states[k].astype(np.float64) for k in states.files if k.startswith(prefix)}
        feature = features(test.astype(np.float64), state, arm)
        logits = linear(feature, state, "3" if arm == "mlp" else "head")
        expected = predictions[prefix[:-1]]
        error = np.max(np.abs(logits - expected))
        passed = bool(np.allclose(logits, expected, atol=5e-5, rtol=3e-5))
        if not passed:
            raise AssertionError(f"NumPy replay outside declared FP64-vs-CUDA-FP32 envelope: {prefix} {error}")
        train_feature = features(train.astype(np.float64), state, arm)
        centered = train_feature - train_feature.mean(0)
        singular = np.linalg.svd(centered, compute_uv=False)
        rows.append({"arm": arm, "seed": seed, "max_logit_error": float(error),
                     "changed_decisions": int(np.sum(logits.argmax(1) != expected.argmax(1))),
                     "numpy_test_accuracy": float(np.mean(logits.argmax(1) == target)),
                     "training_feature_std_minimum": float(train_feature.std(0).min()),
                     "training_feature_std_median": float(np.median(train_feature.std(0))),
                     "centered_training_singular_values": singular.tolist(),
                     "passed": passed})
    output = {"passed": True, "dataset_sha256": sha(data_path.read_bytes()),
              "models_sha256": sha((directory / "selected_models.npz").read_bytes()),
              "all_15_models_independent_forward_replayed": True,
              "torch_imported": False, "retraining_or_selection": False,
              "absolute_tolerance": 5e-5, "relative_tolerance": 3e-5, "rows": rows,
              "scope": "Independent FP64 NumPy forward from sealed model and original UCI inputs; not bitwise Rust parity or retraining evidence."}
    (directory / "NUMPY_FORWARD_REPLAY.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": True, "models": len(rows), "max_logit_error": max(r["max_logit_error"] for r in rows),
                      "changed_decisions": sum(r["changed_decisions"] for r in rows)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path(__file__).with_name("results"))
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    main(args.results, args.data)
