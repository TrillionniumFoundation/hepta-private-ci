"""Frozen subject-cluster analysis of saved predictions; no model evaluation."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

METHODS = ("hcsn", "gelu", "lif", "transformer", "ridge")


def macro_f1(confusion):
    denominator = confusion.sum(-1) + confusion.sum(-2)
    numerator = 2 * np.diagonal(confusion, axis1=-2, axis2=-1)
    values = np.divide(numerator, denominator, out=np.zeros_like(numerator, dtype=float),
                       where=denominator > 0)
    return values.mean(-1)


def analyze(protocol_path, folders, output):
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen":
        raise ValueError("frozen analysis protocol required")
    protocol_hash = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
    manifest_path = protocol_path.parent / protocol["source_manifest"]
    manifest_hash = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    manifest = json.loads(manifest_path.read_text())
    for entry in manifest["files"]:
        if hashlib.sha256((protocol_path.parent / entry["path"]).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("frozen source mismatch")
    jobs = {}
    for folder in folders:
        summary = json.loads((folder / "summary.json").read_text())
        if (summary["status"] != "complete" or not summary["frozen_identity_after"]
                or summary["protocol_sha256"] != protocol_hash
                or summary["source_manifest_sha256"] != manifest_hash or summary["seed"] in jobs):
            raise ValueError("all three distinct seed jobs must be fully complete under this protocol")
        jobs[summary["seed"]] = (folder, summary)
    seeds = protocol["training"]["seeds"]
    if set(jobs) != set(seeds):
        raise ValueError("no overall comparison until all declared training seeds complete")
    qualification_hashes = {item[1]["qualification_sha256"] for item in jobs.values()}
    if len(qualification_hashes) != 1:
        raise ValueError("all seed jobs must use the same qualification receipt")
    subjects = protocol["data"]["test_subject_ids"]
    counts = np.zeros((len(METHODS), len(seeds), len(subjects), 6, 6), dtype=np.int64)
    identities, details = [], []
    reference = None
    for j, seed in enumerate(seeds):
        folder, summary = jobs[seed]
        results = {row["model"]: row for row in summary["model_results"]}
        if set(results) != set(METHODS):
            raise ValueError("incomplete method panel")
        for m, name in enumerate(METHODS):
            record = results[name]
            if record["status"] != "complete" or record["test_evaluations_started"] != 1:
                raise ValueError("method did not complete exactly one selected test evaluation")
            path = folder / name / "test_predictions.npz"
            with np.load(path, allow_pickle=False) as archive:
                scores, labels = archive["scores"], archive["labels"]
                subject, indices = archive["subjects"], archive["official_window_indices"]
                predicted = archive["predictions"]
            if (scores.shape != (protocol["data"]["subset_counts"][2], 6)
                    or not np.isfinite(scores).all() or not np.array_equal(predicted, scores.argmax(1))
                    or not np.array_equal(indices, np.arange(len(labels)))
                    or set(np.unique(subject)) != set(subjects)):
                raise ValueError("malformed saved test predictions")
            if reference is None:
                reference = (labels, subject, indices)
            if not all(np.array_equal(a, b) for a, b in zip(reference, (labels, subject, indices))):
                raise ValueError("paired methods do not have identical test labels and subjects")
            for s, identifier in enumerate(subjects):
                selected = subject == identifier
                counts[m, j, s] = np.bincount(6 * labels[selected] + predicted[selected], minlength=36).reshape(6, 6)
            confusion = counts[m, j].sum(0)
            score64 = scores.astype(np.float64)
            shifted = score64 - score64.max(1, keepdims=True)
            ce = float(np.mean(np.log(np.exp(shifted).sum(1)) - shifted[np.arange(len(labels)), labels]))
            f1 = float(macro_f1(confusion))
            if (record["test"]["confusion"] != confusion.tolist()
                    or abs(f1 - record["test"]["macro_f1"]) > 1e-12
                    or abs(ce - record["test"]["cross_entropy"]) > 1e-12):
                raise ArithmeticError("saved metrics disagree with saved predictions")
            identities.append({"seed": seed, "model": name, "prediction_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            details.append({"seed": seed, "model": name, "macro_f1": f1,
                            "cross_entropy": ce, "accuracy": float(np.trace(confusion) / confusion.sum()),
                            "elapsed_seconds": record["elapsed_seconds"], "ledger": record["ledger"],
                            "first_validation_thresholds": record.get("first_validation_thresholds")})
    specification = protocol["analysis"]
    repetitions = specification["paired_subject_cluster_bootstrap_replicates"]
    rng = np.random.default_rng(specification["bootstrap_seed"])
    sample = rng.integers(0, len(subjects), size=(repetitions, len(subjects)))
    weights = np.stack([np.bincount(row, minlength=len(subjects)) for row in sample])
    boot_counts = np.einsum("rs,mjsab->rmjab", weights, counts)
    boot_means = macro_f1(boot_counts).mean(-1)
    point = macro_f1(counts.sum(2)).mean(-1)
    comparisons = []
    for m, name in enumerate(METHODS[1:], 1):
        interval = np.quantile(boot_means[:, 0] - boot_means[:, m], [0.025, 0.975], method="linear")
        comparisons.append({"difference": "hcsn-minus-" + name, "mean_macro_f1_difference": float(point[0] - point[m]),
                            "descriptive_95_percent_interval": interval.tolist()})
    result = {"schema": "hcsn.har.subject-bootstrap.v1", "protocol_sha256": protocol_hash,
              "source_manifest_sha256": manifest_hash,
              "qualification_sha256": next(iter(qualification_hashes)),
              "seed_job_costs": [{"seed": seed, "elapsed_seconds": jobs[seed][1]["elapsed_seconds"],
                                  "shared_ledger": jobs[seed][1]["ledger"],
                                  "qualification_prior_shared_seconds": jobs[seed][1]["qualification_prior_shared_seconds"]}
                                 for seed in seeds],
              "seeds": seeds, "subjects": subjects, "replicates": repetitions,
              "numpy_version": np.__version__, "mean_macro_f1": dict(zip(METHODS, point.tolist())),
              "comparisons": comparisons, "per_seed": details, "prediction_identities": identities,
              "scope": "paired subject-cluster resampling conditional on three fixed training seeds; descriptive, not an optimized-architecture or large-model claim"}
    output.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(output / "bootstrap_arrays.npz", subject_confusions=counts,
                        resample_weights=weights, resampled_mean_f1=boot_means)
    (output / "analysis.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--seed-output", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    report = analyze(arguments.protocol.resolve(), arguments.seed_output, arguments.output)
    print(json.dumps({"mean_macro_f1": report["mean_macro_f1"], "comparisons": report["comparisons"]}, indent=2))
