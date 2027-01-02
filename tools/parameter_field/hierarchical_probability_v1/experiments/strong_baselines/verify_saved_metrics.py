"""Read-only model evaluation; no estimator construction, fit, or selection."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

import numpy as np
from sklearn.datasets import load_digits


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metrics(log_probability, labels):
    prediction = log_probability.argmax(axis=1)
    correct = int(np.sum(prediction == labels))
    return {"mean_nll": float(-log_probability[np.arange(len(labels)), labels].mean()),
            "correct": correct, "rows": len(labels), "accuracy": correct/len(labels),
            "predicted_label_counts": np.bincount(prediction, minlength=10).tolist()}


def run(experiment, baseline, output):
    if output.exists():
        raise ValueError("refusing to overwrite readback")
    report = json.loads((baseline / "first_run/result.json").read_text())
    original = json.loads((experiment / "result.json").read_text())
    frozen = experiment / "frozen_data.npz"
    assert sha(frozen) == report["original_data_sha256"] == original["frozen_data_sha256"]
    saved_data = np.load(frozen, allow_pickle=False)
    pixels, labels = load_digits(return_X_y=True)
    ids = {split: saved_data[split+"_ids"] for split in ("train", "test")}
    combined = np.concatenate((ids["train"], ids["test"]))
    assert np.array_equal(np.sort(combined), np.arange(len(labels)))
    assert len(np.unique(combined)) == len(labels) == 1797
    label_vectors = {split: saved_data[split+"_labels"] for split in ids}
    for split in ids:
        assert np.array_equal(labels[ids[split]], label_vectors[split])
    centers = saved_data["centers"]
    assert np.array_equal(centers, pixels[ids["train"]][original["train_center_indices"]]/16)
    gate_reconstruction = {}
    for split in ids:
        distance = np.square(pixels[ids[split], None, :]/16-centers[None, :, :]).sum(axis=2)
        logits = -distance/4
        values = np.exp(logits-logits.max(axis=1, keepdims=True))
        values /= values.sum(axis=1, keepdims=True)
        scaled = values*2**24
        integer = np.floor(scaled).astype(np.int64)
        for row in range(len(integer)):
            remainder = 2**24-int(integer[row].sum())
            order = np.argsort(-(scaled[row]-integer[row]), kind="stable")
            integer[row, order[:remainder]] += 1
        assert np.array_equal(integer, saved_data[split+"_gates"])
        gate_reconstruction[split] = {"exact_integer_equal": True, "rows": len(integer)}
    results = {}
    for name, source_record in report["models"].items():
        path = baseline / "first_run" / source_record["artifact"]
        assert sha(path) == source_record["artifact_sha256"]
        saved = np.load(path, allow_pickle=False)
        assert np.array_equal(saved["classes"], np.arange(10))
        result = {"artifact_sha256": sha(path), "splits": {}}
        for split in ids:
            x = (saved_data[split+"_gates"].astype(np.float64)/2**24 if name == "same_gates_softmax"
                 else pixels[ids[split]]/16)
            scores = x @ saved["coefficients"].T+saved["intercept"]
            centered = scores-scores.max(axis=1, keepdims=True)
            log_probability = centered-np.log(np.exp(centered).sum(axis=1, keepdims=True))
            assert np.isfinite(log_probability).all()
            actual = metrics(log_probability, label_vectors[split])
            actual["max_probability_error_vs_archived_predict_proba"] = float(np.max(
                np.abs(np.exp(log_probability)-saved[split+"_probabilities"])))
            actual["mean_nll_difference_vs_original_report"] = actual["mean_nll"]-source_record[split]["mean_nll"]
            assert actual["correct"] == source_record[split]["correct"]
            assert abs(actual["mean_nll_difference_vs_original_report"]) <= 1e-12
            result["splits"][split] = actual
        results[name] = result
    manifest = json.loads((experiment / "final.json").read_text())
    payload = (experiment / "final.f64").read_bytes()
    assert hashlib.sha256(payload).hexdigest() == manifest["payload_sha256"]
    children, tokens = manifest["children"], manifest["tokens"]
    internal = [node for node, row in enumerate(children) if row]
    slots = {node: slot for slot, node in enumerate(internal)}
    parents = {}
    for node, row in enumerate(children):
        for edge, child in enumerate(row):
            parents[child] = (node, edge)
    leaves = {token: node for node, token in enumerate(tokens) if token is not None}
    words = iter(struct.iter_unpack("<d", payload))
    rows = tuple(tuple(tuple(F.from_float(next(words)[0]) for _ in children[node]) for node in internal)
                 for _ in range(manifest["components"]))
    leaf_probabilities = []
    components = []
    for j, block in enumerate(rows):
        probabilities = []
        for token in range(10):
            value, node = F(1), leaves[token]
            while node:
                node, edge = parents[node]
                value *= block[slots[node]][edge]
            probabilities.append(value)
        assert sum(probabilities) == 1
        maximum = max(probabilities)
        components.append({"component": j, "dominant_labels": [i for i,p in enumerate(probabilities) if p==maximum],
                           "maximum_probability_exact": str(maximum), "maximum_probability": float(maximum),
                           "over_half_labels": [i for i,p in enumerate(probabilities) if p>F(1,2)],
                           "leaf_probabilities_exact": list(map(str, probabilities))})
        leaf_probabilities.append(list(map(float, probabilities)))
    pft = {"components": components, "splits": {}, "final_manifest_sha256": sha(experiment / "final.json"),
           "final_parameter_sha256": hashlib.sha256(payload).hexdigest()}
    for split in ids:
        probability = saved_data[split+"_gates"].astype(np.float64)/2**24 @ np.array(leaf_probabilities)
        actual = metrics(np.log(probability), label_vectors[split])
        expected = original["final"][split]
        assert abs(actual["mean_nll"]-expected["mean_nll_float64"]) <= 1e-12
        assert actual["accuracy"] == expected["accuracy"]
        pft["splits"][split] = actual
    result = {"status": "passed", "fits_performed": 0, "source_sha256": sha(Path(__file__)),
              "frozen_data_sha256": sha(frozen), "split_partition_exact": True,
              "train_rows": len(ids["train"]), "test_rows": len(ids["test"]),
              "current_pixels_float64_bytes_sha256": hashlib.sha256(np.ascontiguousarray(pixels).tobytes()).hexdigest(),
              "current_pixels_note": "Original NPZ did not store all pixels; current loader labels, train-only centers and all rounded gates independently matched the frozen artifacts.",
              "current_centers_exact_equal": True, "gate_reconstruction": gate_reconstruction,
              "baseline_readback": results, "pft_readback": pft}
    output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "fits_performed": 0, "result": str(output),
                      "components": [{k:v for k,v in row.items() if k!='leaf_probabilities_exact'} for row in components],
                      "metrics": {name: value['splits'] for name,value in results.items()},
                      "pft_metrics": pft['splits']},indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.experiment,args.baseline,args.output)
