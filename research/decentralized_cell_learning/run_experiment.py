"""Reproduce a fixed public regression panel through reference and native Cell heads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import time

# Fix thread count before importing numerical libraries; timings remain machine-specific.
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np

ROOT = Path(__file__).resolve().parent
Q24 = 1 << 24
LAMBDA = 4.0
SEEDS = (7, 19, 41, 73, 101)
BLOCKS = ((0, 16), (16, 32), (32, 48), (48, 60))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def exact_moments(x, y):
    """Independent Python integer reference, not the production aggregator."""
    a, b = x.astype(object), y.astype(object)
    return a.T @ a, a.T @ b


def solve(g, h, prior_strength=LAMBDA):
    return np.linalg.solve(np.asarray(g, dtype=float) / Q24**2 + prior_strength * np.eye(len(g)),
                           np.asarray(h, dtype=float) / Q24**2)


def fit_gradient(kind, rate, a, b, optimum, steps=5000):
    w = np.zeros_like(b)
    first, second = np.zeros_like(w), np.zeros_like(w)
    denominator = max(1.0, optimum[1])
    target = optimum[0]
    tick = time.perf_counter_ns()
    for step in range(1, steps + 1):
        gradient = 2 * (a @ w - b)
        if kind == "gd":
            w -= rate * gradient
        else:
            first = .9 * first + .1 * gradient
            second = .999 * second + .001 * gradient**2
            w -= rate * (first / (1 - .9**step)) / (np.sqrt(second / (1 - .999**step)) + 1e-8)
        delta = w - target
        gap = float(np.sum(delta * (a @ delta))) * optimum[2]
        if gap / denominator <= 1e-10:
            break
    elapsed = time.perf_counter_ns() - tick
    return w, {"rate": rate, "steps": step, "normalized_objective_gap": gap / denominator,
               "converged": gap / denominator <= 1e-10, "elapsed_ns": elapsed}


def score(scores, data, masks):
    prediction = np.argmax(scores, axis=1)
    truth = data["labels"]
    output = {}
    for label, mask in masks.items():
        n = int(mask.sum())
        output[label] = {"n": n, "correct": int(np.sum(prediction[mask] == truth[mask])),
                         "accuracy": float(np.mean(prediction[mask] == truth[mask])) if n else None}
    return output


def masks_for(data):
    test = (data["split"] == 2) & ~data["repeated"]
    result = {"dev": data["split"] == 1, "test": test,
              "test_seen_languages": test & (data["language"] < 4),
              "test_unseen_languages": test & (data["language"] >= 4)}
    for j, name in enumerate(data["locales"]):
        result["language/" + name] = test & (data["language"] == j)
    for j, name in enumerate(data["domains"]):
        result["domain/" + name] = test & (data["action_domain"][data["labels"]] == j)
    for j, name in enumerate(data["action_ids"]):
        result["intent/" + name] = test & (data["labels"] == j)
    return result


def mathematical_fixtures():
    latent = np.tile([-1.0, 1.0], 128)
    lost = np.ones((len(latent), 1))
    full = np.column_stack([latent, np.ones(len(latent))])
    def predict(features):
        return features @ np.linalg.solve(features.T @ features + 4 * np.eye(features.shape[1]),
                                           features.T @ latent)
    lost_mse = float(np.mean((predict(lost) - latent)**2))
    recovered_mse = float(np.mean((predict(full) - latent)**2))
    opposite_teachers = np.column_stack([np.ones(len(latent)), -np.ones(len(latent))])
    mixed_mse = float(np.mean((opposite_teachers.mean(axis=1) - latent)**2))
    local = [float(np.linalg.solve([[value**2 + 1]], [value**2])[0]) for value in (1, 3)]
    assert lost_mse == mixed_mse == 1 and recovered_mse < lost_mse
    return {"kind": "executed synthetic algebra controls", "rows": len(latent),
            "lost_feature_mse": lost_mse, "restored_feature_mse": recovered_mse,
            "conflicting_teachers_uniform_mse": mixed_mse,
            "correct_single_prior_two_samples": float(np.linalg.solve([[3.]], [2.])[0]),
            "duplicated_prior_two_samples": float(np.linalg.solve([[4.]], [2.])[0]),
            "local_head_average": float(np.mean(local)),
            "local_head_average_split_prior": float(np.mean([
                np.linalg.solve([[value**2 + .5]], [value**2])[0] for value in (1, 3)])),
            "pooled_head": float(np.linalg.solve([[11.]], [10.])[0])}


def native_runs(binary, data, provenance, xq, train, shards, reference, out):
    binary_receipt = {"name": binary.name, "sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
    rows = [{"sample_id": digest([provenance["panel_sha256"], int(data["source_id"][i]),
                                   str(data["locales"][data["language"][i]])]),
             "features_q24": xq[i, :-1].tolist(), "label": int(data["labels"][i])} for i in train]
    layouts = {"centralized": [np.arange(len(train))], "non_iid": shards}
    weights, predictions, records = {}, {}, []
    for layout, indices in layouts.items():
        blocks, all_scores = [], []
        for block, (low, high) in enumerate(BLOCKS):
            tick = time.perf_counter_ns()
            payload = {
                "encoder_digest": digest([provenance["encoder_source"], provenance["feature_axes"]]),
                "feature_schema_digest": digest(["MASSIVE-m-frozen-PCA", 63]),
                "normalization_digest": digest(["int8/31 -> Q24 nearest even", 1]),
                "target_units_digest": digest("one-hot action utility in common score units"),
                "generation": 1, "feature_width": 63,
                "action_ids": data["action_ids"][low:high].tolist(), "lambda": LAMBDA,
                "prior_parameters": [0.0] * ((high - low) * 64),
                "cell_id": f"massive-block-{block}",
                "template_weights_q24": [0] * (63 * (high - low + 2)),
                "template_bias_q24": [0] * (high - low + 2), "abstain_threshold_q24": 0,
                "query_features_q24": xq[:, :-1].tolist(), "shards": []}
            for subset in indices:
                payload["shards"].append([
                    {"sample_id": rows[i]["sample_id"], "features_q24": rows[i]["features_q24"],
                     "targets_q24": [Q24 * int(rows[i]["label"] == j) for j in range(low, high)]}
                    for i in subset])
            request = json.dumps(payload, separators=(",", ":")).encode()
            preparation = time.perf_counter_ns() - tick
            record = {"layout": layout, "block": block,
                      "request_sha256": hashlib.sha256(request).hexdigest(),
                      "request_bytes": len(request), "json_preparation_ns": preparation,
                      "binary": binary_receipt}
            receipt_path = out / "native" / f"{layout}_{block}.json"
            tick = time.perf_counter_ns()
            try:
                completed = subprocess.run([str(binary)], input=request, capture_output=True,
                                           timeout=60, check=False)
            except (OSError, subprocess.TimeoutExpired) as error:
                record.update(status="failed", error=str(error), process_wall_ns=time.perf_counter_ns() - tick)
                save(receipt_path, record)
                return {"status": "failed", "binary": binary_receipt, "failed_receipt": str(receipt_path),
                        "error": str(error), "completed_records": records}
            wall = time.perf_counter_ns() - tick
            record.update(process_wall_ns=wall, returncode=completed.returncode,
                          reply_bytes=len(completed.stdout), stderr=completed.stderr.decode(errors="replace"))
            if completed.returncode:
                record.update(status="failed", stdout=completed.stdout.decode(errors="replace"))
                save(receipt_path, record)
                return {"status": "failed", "binary": binary_receipt, "failed_receipt": str(receipt_path),
                        "error": "native process returned a nonzero exit status", "completed_records": records}
            tick = time.perf_counter_ns()
            try:
                reply = json.loads(completed.stdout)
                record.update(json_parse_ns=time.perf_counter_ns() - tick, native=reply)
                save(receipt_path, record)
                parameters = np.array(reply["parameters_f64"]).reshape(high - low, 64).T
                parameter_error = float(np.max(abs(parameters - reference[:, low:high])))
                assert parameter_error <= 1e-8 and reply["sample_count"] == len(train)
                actual = np.array(reply["query_action_scores_q24"], dtype=np.int64)
                assert actual.shape == (len(xq), high - low)
                compiled_weights = np.array(reply["weights_q24"], dtype=np.int64).reshape(high - low + 2, 63)
                compiled_bias = np.array(reply["bias_q24"], dtype=np.int64)
                accumulator = xq[:, :-1] @ compiled_weights[:high - low].T + compiled_bias[:high - low] * Q24
                # Bounded 63-dimensional products fit i64; match native truncation toward zero.
                expected = np.where(accumulator >= 0, accumulator // Q24, -((-accumulator) // Q24))
                assert np.array_equal(actual, expected)
                output_error = float(np.max(abs(actual / Q24 - (xq / Q24) @ parameters)))
                assert output_error <= reply["feature_box_output_quantization_error_bound"] + 1e-12
            except (ValueError, KeyError, AssertionError) as error:
                record.update(status="failed", error=f"{type(error).__name__}: {error}",
                              stdout=completed.stdout.decode(errors="replace"))
                save(receipt_path, record)
                return {"status": "failed", "binary": binary_receipt, "failed_receipt": str(receipt_path),
                        "error": record["error"], "completed_records": records}
            record.update(status="passed", parameter_error=parameter_error,
                          integer_query_reference_equal=True, observed_query_quantization_error=output_error)
            save(receipt_path, record)
            records.append({key: value for key, value in record.items() if key != "native"} | {
                "native": {key: value for key, value in reply.items()
                           if key not in ("query_action_scores_q24", "parameters_f64", "weights_q24", "bias_q24")}})
            blocks.append((reply["weights_q24"], reply["bias_q24"]))
            all_scores.append(actual)
        weights[layout] = blocks
        predictions[layout] = np.column_stack(all_scores)
    layouts_equal = weights["centralized"] == weights["non_iid"] and np.array_equal(
        predictions["centralized"], predictions["non_iid"])
    if not layouts_equal:
        return {"status": "failed", "binary": binary_receipt, "records": records,
                "layouts_bitwise_equal": False, "error": "centralized and non-IID native outputs differ"}
    native_scores = predictions["centralized"]
    return {"status": "executed", "binary": binary_receipt, "records": records, "layouts_bitwise_equal": True,
            "argmax_disagreements_with_float64": int(np.sum(np.argmax(native_scores, axis=1) !=
                                                               np.argmax(xq / Q24 @ reference, axis=1))),
            "metrics": score(native_scores, data, masks_for(data))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, help="built head_ridge_fit executable")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    start = time.perf_counter_ns()
    provenance = json.loads((ROOT / "fixture_provenance.json").read_text())
    assert hashlib.sha256((ROOT / "massive_fixture.npz").read_bytes()).hexdigest() == provenance["fixture_sha256"]
    with np.load(ROOT / "massive_fixture.npz", allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    xq = np.column_stack([np.rint(data["features_int8"].astype(float) / 31 * Q24).astype(np.int64),
                          np.full(len(data["labels"]), Q24, dtype=np.int64)])
    x = xq / Q24
    train = np.flatnonzero((data["split"] == 0) & (data["support"] != 0))
    y = np.eye(60)[data["labels"][train]]
    yq = np.rint(y * Q24).astype(np.int64)
    shards = [np.flatnonzero(data["language"][train] == j) for j in range(4)]
    assert len(train) == 114 and all(len(part) for part in shards)
    preparation = time.perf_counter_ns() - start
    tick = time.perf_counter_ns()
    g, h = exact_moments(xq[train], yq)
    moments_elapsed = time.perf_counter_ns() - tick
    tick = time.perf_counter_ns()
    local = [exact_moments(xq[train[part]], yq[part]) for part in shards]
    merged_g, merged_h = sum(v[0] for v in local), sum(v[1] for v in local)
    merged_elapsed = time.perf_counter_ns() - tick
    assert np.array_equal(g, merged_g) and np.array_equal(h, merged_h)
    a = np.asarray(g, dtype=float) / Q24**2 + LAMBDA * np.eye(64)
    b = np.asarray(h, dtype=float) / Q24**2
    optimum = np.linalg.solve(a, b)
    objective = float(np.sum((x[train] @ optimum - y)**2) + LAMBDA * np.sum(optimum**2))
    local_weights = [solve(gg, hh) for gg, hh in local]
    models = {"centralized_ridge": optimum, "sharded_ridge": solve(merged_g, merged_h),
              "local_uniform_average": np.mean(local_weights, axis=0),
              "local_weighted_average": np.average(local_weights, axis=0, weights=list(map(len, shards)))}
    split_prior_weights = [solve(gg, hh, LAMBDA * len(part) / len(train))
                           for (gg, hh), part in zip(local, shards)]
    models["local_weighted_average_split_prior"] = np.average(
        split_prior_weights, axis=0, weights=list(map(len, shards)))
    setup_tick = time.perf_counter_ns()
    lipschitz = 2 * np.linalg.eigvalsh(a)[-1] / len(train)
    spectral_elapsed = time.perf_counter_ns() - setup_tick
    tuning, selected = {}, {}
    for kind, rates in (("gd", [v / lipschitz for v in (.25, .75, 1.5, 1.9)]),
                        ("adam", [.001, .01, .03, .1])):
        fits = [fit_gradient(kind, rate, a / len(train), b / len(train),
                             (optimum, objective, len(train))) for rate in rates]
        index = min(range(len(fits)), key=lambda j: (not fits[j][1]["converged"],
                    fits[j][1]["steps"] if fits[j][1]["converged"] else fits[j][1]["normalized_objective_gap"]))
        models[kind] = fits[index][0]
        selected[kind] = fits[index][1]
        tuning[kind] = {"configurations": [v[1] for v in fits], "chosen_index": index,
                        "total_elapsed_ns": sum(v[1]["elapsed_ns"] for v in fits)}
    # Warm and interleave cached solver paths. No ordering is selected by measured speed.
    runs = {key: [] for key in ("centralized_ridge", "sharded_ridge", "gd", "adam")}
    def run_method(key):
        if key == "centralized_ridge":
            return np.linalg.solve(a, b)
        if key == "sharded_ridge":
            return solve(sum(v[0] for v in local), sum(v[1] for v in local))
        return fit_gradient(key, selected[key]["rate"], a / len(train), b / len(train),
                            (optimum, objective, len(train)), selected[key]["steps"])[0]
    for key in runs:
        run_method(key)
    for repetition in range(7):
        order = list(runs)
        order = order[repetition % 4:] + order[:repetition % 4]
        for key in order:
            tick = time.perf_counter_ns()
            run_method(key)
            runs[key].append(time.perf_counter_ns() - tick)
    # Supplemental timing starts from the saved observations for every method.
    # Teacher/encoder execution and training-only calibration are explicitly outside it.
    fitting_runs = {key: [] for key in runs}
    def fit_from_fixture(key):
        fixture = ROOT / "massive_fixture.npz"
        assert hashlib.sha256(fixture.read_bytes()).hexdigest() == provenance["fixture_sha256"]
        with np.load(fixture, allow_pickle=False) as archive:
            observed = {name: archive[name] for name in ("features_int8", "labels", "language", "split", "support")}
        admitted = np.flatnonzero((observed["split"] == 0) & (observed["support"] != 0))
        features = np.column_stack([
            np.rint(observed["features_int8"][admitted].astype(float) / 31 * Q24).astype(np.int64),
            np.full(len(admitted), Q24, dtype=np.int64)])
        targets = np.eye(60, dtype=np.int64)[observed["labels"][admitted]] * Q24
        if key == "sharded_ridge":
            portions = [np.flatnonzero(observed["language"][admitted] == j) for j in range(4)]
            moments = [exact_moments(features[part], targets[part]) for part in portions]
            gram, rhs = sum(v[0] for v in moments), sum(v[1] for v in moments)
        else:
            gram, rhs = exact_moments(features, targets)
        if key in ("centralized_ridge", "sharded_ridge"):
            return solve(gram, rhs)
        matrix = np.asarray(gram, dtype=float) / Q24**2 + LAMBDA * np.eye(64)
        right = np.asarray(rhs, dtype=float) / Q24**2
        return fit_gradient(key, selected[key]["rate"], matrix / len(admitted), right / len(admitted),
                            (optimum, objective, len(admitted)), selected[key]["steps"])[0]
    for key in fitting_runs:
        fit_from_fixture(key)
    for repetition in range(7):
        order = list(fitting_runs)
        order = order[repetition % 4:] + order[:repetition % 4]
        for key in order:
            tick = time.perf_counter_ns()
            fitted = fit_from_fixture(key)
            fitting_runs[key].append(time.perf_counter_ns() - tick)
            assert np.max(abs(fitted - models[key])) <= 1e-12
    eval_tick = time.perf_counter_ns()
    masks = masks_for(data)
    evaluated = {}
    for name, model in models.items():
        error = model - optimum
        evaluated[name] = {"parameter_error": float(np.max(abs(error))),
                           "objective_gap": float(np.sum(error * (a @ error))),
                           "metrics": score(x @ model, data, masks)}
    control = []
    full_scores = x @ optimum
    for seed in SEEDS:
        random = np.random.default_rng(seed)
        shuffled = np.column_stack([full_scores[random.permutation(len(x)), low:high] for low, high in BLOCKS])
        control.append({"seed": seed, "metrics": score(shuffled, data, masks)})
    held_names = ("email", "transport")
    held_domains = np.isin(data["action_domain"][data["labels"]],
                           [list(data["domains"]).index(name) for name in held_names])
    kept = train[~held_domains[train]]
    hold_g, hold_h = exact_moments(xq[kept], np.eye(60, dtype=np.int64)[data["labels"][kept]] * Q24)
    held = score(x @ solve(hold_g, hold_h), data,
                 {"withheld_semantic_domains": masks["test"] & held_domains,
                  "remaining_domains": masks["test"] & ~held_domains})
    validation_elapsed = time.perf_counter_ns() - eval_tick
    report = {"protocol_sha256": hashlib.sha256((ROOT / "PROTOCOL.md").read_bytes()).hexdigest(),
              "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "protocol_notes_sha256": hashlib.sha256((ROOT / "PROTOCOL_NOTES.md").read_bytes()).hexdigest(),
              "fixture_sha256": provenance["fixture_sha256"], "source_commit": provenance["commit"],
              "scope": "new offline regression and native integration; cached public observations",
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "platform": platform.system(), "machine": platform.machine(), "blas_threads": 1},
              "objective": {"lambda": LAMBDA, "convention": "sum squared error, bias regularized", "prior": "zero"},
              "secondary_local_split_prior": {"lambda_by_shard": [LAMBDA * len(part) / len(train) for part in shards],
                                               "averaging": "sample count weighted"},
              "counts": {"train": len(train), "shards": list(map(len, shards)), "all_rows": len(x)},
              "exact_moments_equal": True, "methods": evaluated, "gradient_tuning": tuning,
              "timings": {"preparation_ns": preparation, "reference_exact_moments_ns": moments_elapsed,
                          "reference_shard_moments_and_merge_ns": merged_elapsed, "spectral_setup_ns": spectral_elapsed,
                          "validation_ns": validation_elapsed, "cached_repeats_ns": runs,
                          "cached_median_ns": {key: statistics.median(value) for key, value in runs.items()},
                          "fitting_from_fixture_repeats_ns": fitting_runs,
                          "fitting_from_fixture_median_ns": {key: statistics.median(value) for key, value in fitting_runs.items()}},
              "message_shuffle": control, "semantic_holdout": {"domains": held_names, "train_remaining": len(kept), "metrics": held},
              "mathematical_fixtures": mathematical_fixtures(),
              "native": {"status": "not_run", "reason": "no executable supplied"}}
    if args.native:
        save(args.output / "results.json", report)
        try:
            report["native"] = native_runs(args.native.resolve(), data, provenance, xq, train, shards, optimum, args.output)
        except OSError as error:
            report["native"] = {"status": "failed", "error": str(error)}
    report["total_process_elapsed_ns"] = time.perf_counter_ns() - start
    save(args.output / "results.json", report)
    print(json.dumps({key: value["metrics"]["test"] for key, value in evaluated.items()}))
    if report["native"]["status"] == "failed":
        raise SystemExit("Native qualification failed; reference results and failure receipts were retained.")


if __name__ == "__main__":
    main()
