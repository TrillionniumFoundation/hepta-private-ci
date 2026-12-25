"""Descriptive fixed-output audit and paired bootstrap; never train or select."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

SEEDS = (1103, 2207, 3301)
REPLICATES, RANDOM_SEED = 20000, 20261220


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def read_npz(path):
    with np.load(path, allow_pickle=False) as data:
        return {k: data[k].copy() for k in data.files}


def write_json(path, data):
    with path.open("x") as handle:
        json.dump(data, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def path_audit(run):
    directory = run / "single_path"
    manifest = read_json(directory / "manifest.json")
    for name, digest in manifest["files"].items():
        require(Path(name).name == name and sha(directory / name) == digest, "Single-path artifact changed")
    count = calls = total = 0
    minimum, maximum = 10**9, 0
    for seed in SEEDS:
        for arm in ("confidence", "state", "blind", "original", "static"):
            stem = f"{seed}_{arm}"
            lines = gzip.decompress((directory / (stem + ".jsonl.gz")).read_bytes()).decode().splitlines()
            require(len(lines) == 360, "Unexpected path count")
            output = read_npz(directory / (stem + ".npz"))
            for i, line in enumerate(lines):
                value = json.loads(line)
                require(value["independent_mac_check"] and value["last_candidate_preserved"], "Path functional check failed")
                macs = sum(c["input_shape"][-1] * c["output_shape"][-1] for c in value["linear_calls"])
                require(macs == value["macs"] == value["measured_macs"] == value["spent"] == output["macs"][i]
                        and macs <= 18000, "Observed Linear MAC mismatch")
                require(value["id"] == output["id"][i] and value["token"] == output["token"][i]
                        and value["route"] == output["route"][i]
                        and np.array_equal(value["image"], output["image"][i]), "Trace/output payload mismatch")
                count += 1
                calls += len(value["linear_calls"])
                total += macs
                minimum, maximum = min(minimum, macs), max(maximum, macs)
    require(count == 5400 == manifest["executed_paths"] and not manifest["terminal_tree_enumerated"]
            and not manifest["native_hia_used"], "Wrong execution scope")
    return dict(executed_paths=count, actual_linear_calls=calls, total_linear_macs=total,
                min_path_macs=minimum, max_path_macs=maximum, all_trace_payloads_match=True,
                all_file_hashes_match=True, native_hia_used=False, terminal_tree_enumerated=False,
                export_manifest_sha256=sha(directory / "manifest.json"))


def paired_values(run, kind, identities):
    selected = read_json(run / "validation/selection.json")["choices"]
    directory = run / ("test/scores" if kind == "exact_law" else "single_path/sampled_scores")
    summary = read_json(directory / "summary.json")
    metric_cost = "expected_macs" if kind == "exact_law" else "measured_macs"
    values, ids = [], None
    for seed in SEEDS:
        path = directory / f"{seed}.npz"
        data = read_npz(path)
        identities[str(path.relative_to(run))] = sha(path)
        if ids is None:
            ids = data["id"]
        require(np.array_equal(ids, data["id"]) and len(ids) == 360
                and len(np.unique(ids)) == 360, "Paired identifier/order mismatch")
        if kind == "exact_law":
            choice = selected[str(seed)]
            require(summary["seeds"][str(seed)]["selected"] == choice, "Test selection changed")
            require(sha(path) == summary["seeds"][str(seed)]["per_input_sha256"], "Scored values changed")
            actor, static = choice["confidence"], choice["static"]
        else:
            actor, static = "confidence", "static"
        values.append(np.column_stack([data[actor + "::" + k] - data[static + "::" + k]
                                       for k in ("utility", "G", metric_cost)]))
    values = np.stack(values)
    require(np.isfinite(values).all(), "Nonfinite paired values")
    return ids, values


def sampled_summary(run, prior):
    current = read_json(run / "single_path/sampled_scores/summary.json")
    previous = read_json(prior / "single_path/sampled_scores/summary.json")
    rows = []
    for seed in SEEDS:
        policies = current["seeds"][str(seed)]["policies"]
        for arm in ("confidence", "state", "blind", "original", "static"):
            metrics = policies[arm]
            numeric = [k for k, value in metrics.items() if isinstance(value, (int, float))]
            references = {"selected_static": policies["static"], "original_actor_1536": policies["original"],
                          "matching_prior_policy": previous["seeds"][str(seed)]["policies"][arm]}
            rows.append(dict(seed=seed, arm=arm, metrics=metrics, delta_vs={name:
                {k: metrics[k] - reference[k] for k in numeric} for name, reference in references.items()}))
    means = {}
    for arm in ("confidence", "state", "blind", "original", "static"):
        same = [row for row in rows if row["arm"] == arm]
        keys = [k for k in same[0]["metrics"] if k != "route_counts"]
        means[arm] = {k: float(np.mean([row["metrics"][k] for row in same])) for k in keys}
        means[arm]["route_counts"] = {route: sum(row["metrics"]["route_counts"].get(route, 0) for row in same)
                                     for route in ("STOP", "T", "TI", "I", "IT")}
    return dict(rows=rows, three_seed_means=means)


def analyze(args):
    run, prior, out = map(Path, (args.run, args.prior_run, args.output))
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "single_path_audit.json", path_audit(run))
    write_json(out / "single_path_review.json", sampled_summary(run, prior))
    identities = {"validation/selection.json": sha(run / "validation/selection.json")}
    exact_ids, exact = paired_values(run, "exact_law", identities)
    sampled_ids, sampled = paired_values(run, "single_path", identities)
    require(np.array_equal(exact_ids, sampled_ids), "Exact/sample cohorts differ")
    # One id is the resampling unit. Its three paired seed differences travel together.
    rng = np.random.default_rng(RANDOM_SEED)
    indices = rng.integers(0, len(exact_ids), size=(REPLICATES, len(exact_ids)))
    arrays = dict(id=exact_ids, resample_indices=indices.astype(np.uint16),
                  exact_by_seed=exact, single_path_by_seed=sampled)
    report = dict(schema="hepta.fixed-output.paired-bootstrap.v1", unit="input_id, mean of its three seed differences",
        inputs=360, training_seeds=list(SEEDS), replicates=REPLICATES, rng_seed=RANDOM_SEED,
        rng="numpy.random.default_rng PCG64; int64 index draws", numpy_version=np.__version__,
        percentiles=[2.5, 97.5], percentile_method="linear", source_sha256=sha(Path(__file__)),
        input_sha256=identities, scope="Descriptive reused development cohort; not independent generalization proof",
        uncertainty="Fixed models and fixed outputs only; no retraining or new generation draws", results={})
    for kind, seed_values in (("exact_law", exact), ("single_path", sampled)):
        per_input = seed_values.mean(0)
        replicates = np.concatenate([per_input[block].mean(1) for block in np.array_split(indices, 20)])
        arrays[kind + "_per_input"] = per_input
        arrays[kind + "_replicates"] = replicates
        intervals = np.percentile(replicates, [2.5, 97.5], axis=0, method="linear")
        report["results"][kind] = {}
        for j, metric in enumerate(("delta_J", "delta_G", "delta_MAC")):
            values, tolerance = per_input[:, j], (1e-8 if metric == "delta_MAC" else 1e-12)
            signs = {"positive": int((values > 0).sum()), "negative": int((values < 0).sum()), "zero": int((values == 0).sum())}
            stable = {"positive": int((values > tolerance).sum()), "negative": int((values < -tolerance).sum()),
                      "zero": int((np.abs(values) <= tolerance).sum())}
            report["results"][kind][metric] = dict(mean=float(values.mean()), interval=intervals[:, j].tolist(),
                strict_sign_count=signs, strict_sign_fraction={k: v / 360 for k, v in signs.items()},
                numerical_zero_tolerance=tolerance, tolerance_sign_count=stable,
                tolerance_sign_fraction={k: v / 360 for k, v in stable.items()})
    with (out / "bootstrap_arrays.npz").open("xb") as handle:
        np.savez_compressed(handle, **arrays)
    report["arrays_sha256"] = sha(out / "bootstrap_arrays.npz")
    write_json(out / "bootstrap.json", report)
    print(json.dumps(report["results"], indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "prior-run", "output"):
        parser.add_argument("--" + name, required=True)
    analyze(parser.parse_args())
