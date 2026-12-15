"""Locked statistical LDA fit and single sealed evaluation of a frozen head."""
import time

PROCESS_STARTED = time.perf_counter()

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import struct
import sys
import zipfile

import numpy as np
import scipy
from scipy.linalg import cho_factor, cho_solve
from scipy.special import logsumexp
from scipy.stats import binomtest
import sklearn
from sklearn.model_selection import train_test_split

IMPORT_SECONDS = time.perf_counter() - PROCESS_STARTED
ROOT = Path(__file__).resolve().parent
PLAN_SHA = "b7e84f7222590f42b409a425142cab5fd61bb8b0f57b22db3ef3ff4b2fd0a44a"
BASE_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
ZIP_SHA = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
C_SHA = "2cf7cc25cff22673d27d08a1995d3c940b67ed6535b7e28a0eb3518edf5d0d57"
PROBE_SHA = "4104e82ad6a6dd8aa00fce20abe8d2c3f8f0f524beb843437f097a5117271f1c"
REFERENCE_SHA = "cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb"
COMPARATORS = {
    "ce": ("ce_lbfgs_17.bin", "62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335"),
    "ridge": ("ridge_17.bin", "3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411"),
}
ALPHAS = [0.0, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4,
          1e-3, 1e-2, 0.1, 0.25, 0.5, 0.75, 1.0]
SEEDS = (17, 29, 43)
PREFIX = 8 + 4 * 2174


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def write_json(path, value):
    with path.open("xb") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False).encode() + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def now():
    return datetime.now(timezone.utc).isoformat()


def array_sha(value):
    value = np.ascontiguousarray(value)
    return sha(canonical({"dtype": value.dtype.str, "shape": list(value.shape)})
               + b"\0" + value.tobytes())


def sources(directory):
    require(sha((ROOT / "PLAN.md").read_bytes()) == PLAN_SHA, "PLAN_CHANGED")
    lock = json.loads((ROOT / "plan_lock.json").read_text())
    require(lock["plan_sha256"] == PLAN_SHA, "PLAN_LOCK_CHANGED")
    model = (directory / "hcsn-pen-phase-v1.bin").read_bytes()
    archive = (directory / "pendigits.zip").read_bytes()
    require(sha(model) == BASE_SHA and len(model) == 10664, "BASE_CHANGED")
    require(sha(archive) == ZIP_SHA, "DATASET_CHANGED")
    require(sha((directory / "pen_scalar.c").read_bytes()) == C_SHA, "SCALAR_SOURCE_CHANGED")
    require(sha((directory / "pen_probe.py").read_bytes()) == PROBE_SHA, "PROBE_SOURCE_CHANGED")
    spec = importlib.util.spec_from_file_location("_frozen_pen_probe", directory / "pen_probe.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    identity = {
        "plan_sha256": PLAN_SHA, "model_sha256": BASE_SHA, "uci_zip_sha256": ZIP_SHA,
        "scalar_source_sha256": C_SHA, "probe_source_sha256": PROBE_SHA,
        "scalar_library_sha256": sha((directory / "pen_scalar.so").read_bytes()),
        "experiment_source_sha256": sha(Path(__file__).read_bytes()),
        "feature_cache_sha256": sha((directory / "features.npz").read_bytes()),
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
        "sklearn": sklearn.__version__, "platform": platform.platform(),
        "threads": {key: os.environ.get(key) for key in
                    ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
    }
    return model, archive, module.forward, identity


def metrics(logits, labels):
    score = np.asarray(logits, dtype=np.float64)
    require(score.shape == (len(labels), 10) and np.isfinite(score).all(), "INVALID_LOGITS")
    logs = score - logsumexp(score, axis=1)[:, None]
    probabilities = np.exp(logs)
    correct = score.argmax(axis=1) == labels
    brier = np.square(probabilities - np.eye(10)[labels]).sum(axis=1)
    return {
        "correct": int(correct.sum()), "accuracy": float(correct.mean()),
        "nll": float(-logs[np.arange(len(labels)), labels].mean()),
        "brier": float(brier.mean()),
        "class_accuracy": {str(k): float(correct[labels == k].mean()) for k in range(10)},
    }


def statistics(features, labels):
    start = time.perf_counter()
    x = features.astype(np.float64)
    center, scale = x.mean(axis=0), x.std(axis=0)
    require(np.isfinite(scale).all() and (scale > 0).all(), "INVALID_STANDARDIZATION")
    z = (x - center) / scale
    counts = np.bincount(labels, minlength=10)
    require(counts.shape == (10,) and (counts > 0).all(), "MISSING_CLASS")
    means = np.stack([z[labels == k].mean(axis=0) for k in range(10)])
    residual = z - means[labels]
    covariance = residual.T @ residual / len(z)
    covariance = (covariance + covariance.T) / 2
    eigenvalues = np.linalg.eigvalsh(covariance)
    tau = float(np.trace(covariance) / 48)
    require(np.isfinite(covariance).all() and tau > 0, "INVALID_COVARIANCE")
    return {
        "center": center, "scale": scale, "means": means,
        "priors": counts / len(z), "covariance": covariance, "tau": tau,
        "counts": counts, "eigenvalues": eigenvalues,
        "seconds": time.perf_counter() - start,
    }


def solve_head(stats, alpha):
    start = time.perf_counter()
    covariance = (1 - alpha) * stats["covariance"] + alpha * stats["tau"] * np.eye(48)
    rhs = stats["means"].T
    factor = cho_factor(covariance, lower=True, check_finite=True)
    weight = cho_solve(factor, rhs, check_finite=True)
    residual = np.linalg.norm(covariance @ weight - rhs, ord=np.inf)
    denominator = (np.linalg.norm(covariance, ord=np.inf) * np.linalg.norm(weight, ord=np.inf)
                   + np.linalg.norm(rhs, ord=np.inf))
    backward = float(residual / max(np.finfo(float).tiny, denominator))
    require(np.isfinite(weight).all() and backward <= 1e-10, "UNSTABLE_SOLVE")
    bias = np.log(stats["priors"]) - 0.5 * np.einsum("kd,dk->k", stats["means"], weight)
    raw_weight = weight.T / stats["scale"][None, :]
    raw_bias = bias - stats["center"] @ raw_weight.T
    require(np.isfinite(raw_weight).all() and np.isfinite(raw_bias).all(), "NONFINITE_HEAD")
    eigenvalues = (1 - alpha) * stats["eigenvalues"] + alpha * stats["tau"]
    return {
        "weight": weight, "bias": bias, "raw_weight": raw_weight, "raw_bias": raw_bias,
        "seconds": time.perf_counter() - start,
        "diagnostics": {
            "normalized_backward_residual": backward,
            "absolute_residual_inf": float(residual),
            "smallest_eigenvalue": float(eigenvalues[0]),
            "largest_eigenvalue": float(eigenvalues[-1]),
            "condition_2": float(eigenvalues[-1] / eigenvalues[0]),
            "positive_alpha_lower_bound": float(alpha * stats["tau"]),
        },
    }


def serialize(model, head):
    values = np.frombuffer(model, "<f4", offset=8).copy()
    values[2174:2654] = head["raw_weight"].astype(np.float32).ravel()
    values[2654:2664] = head["raw_bias"].astype(np.float32)
    require(np.isfinite(values).all(), "NONFINITE_F32_SERIALIZATION")
    result = model[:8] + values.tobytes()
    require(result[:PREFIX] == model[:PREFIX], "ENCODER_PREFIX_CHANGED")
    return result


def model_values(payload):
    return np.frombuffer(payload, "<f4", offset=8).copy()


def head_record(model, payload):
    before = np.frombuffer(model, "<u4", offset=8)
    after = np.frombuffer(payload, "<u4", offset=8)
    changed = np.flatnonzero(before != after)
    require(all(2174 <= int(i) < 2664 for i in changed), "EDIT_DOMAIN_VIOLATION")
    reconstructed, restored = bytearray(model), bytearray(payload)
    patches = []
    for index in changed:
        i = int(index)
        old, new = int(before[i]), int(after[i])
        struct.pack_into("<I", reconstructed, 8 + 4 * i, new)
        struct.pack_into("<I", restored, 8 + 4 * i, old)
        patches.append([i, f"{old:08x}", f"{new:08x}"])
    require(bytes(reconstructed) == payload and bytes(restored) == model, "PATCH_ROUNDTRIP_FAILED")
    old = model_values(model)[2174:].astype(float)
    new = model_values(payload)[2174:].astype(float)
    return {
        "sha256": sha(payload), "bytes": len(payload), "changed_f32_words": len(changed),
        "preserved_prefix_bytes": PREFIX, "preserved_prefix_sha256": sha(payload[:PREFIX]),
        "head_l2": float(np.linalg.norm(new)), "delta_l2": float(np.linalg.norm(new - old)),
        "parameter_min": float(new.min()), "parameter_max": float(new.max()),
        "inverse_restores_every_original_byte": True,
        "patch_word_index_old_new_u32_hex": patches,
    }


def representation_certificate(features, labels):
    _, inverse = np.unique(features.view(np.uint32), axis=0, return_inverse=True)
    counts = np.zeros((int(inverse.max()) + 1, 10), dtype=np.int64)
    np.add.at(counts, (inverse, labels), 1)
    conflicts = (counts > 0).sum(axis=1) > 1
    irreducible = int((counts.sum(axis=1) - counts.max(axis=1)).sum())
    return {
        "scope": "TRAIN_ONLY_BIT_IDENTICAL_F32_FEATURES",
        "rows": len(labels), "unique_feature_vectors": len(counts),
        "conflicting_label_groups": int(conflicts.sum()),
        "rows_in_conflicting_groups": int(counts[conflicts].sum()),
        "deterministic_readout_minimum_training_errors": irreducible,
        "deterministic_readout_training_accuracy_upper_bound": 1 - irreducible / len(labels),
        "linear_separability_proven": False,
    }


def fit(source, run):
    start = time.perf_counter()
    require(not run.exists(), "FIT_DIRECTORY_ALREADY_EXISTS")
    model, archive, forward, identity = sources(source)
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        train_bytes = zipped.read("pendigits.tra")
    raw = np.loadtxt(io.BytesIO(train_bytes), delimiter=",", dtype=np.uint8)
    with np.load(source / "features.npz") as cache:
        features, labels = cache["train_x"].copy(), cache["train_y"].copy()
    require(raw.shape == (7494, 17) and np.array_equal(labels, raw[:, -1]), "TRAIN_ROWS_CHANGED")
    source_seconds = time.perf_counter() - start
    stamp = time.perf_counter()
    rebuilt, _, _ = forward(raw[:, :16])
    require(np.array_equal(rebuilt.view(np.uint32), features.view(np.uint32)), "TRAIN_FEATURES_CHANGED")
    feature_seconds = time.perf_counter() - stamp
    identity.update(train_features_sha256=array_sha(features), train_labels_sha256=array_sha(labels),
                    training_member_sha256=sha(train_bytes))
    selections, candidates, geometry, patches = [], [], {}, {}
    candidate_payloads = {}
    for seed in SEEDS:
        phase = time.perf_counter()
        train, valid = train_test_split(np.arange(len(labels)), test_size=0.2,
                                       random_state=seed, stratify=labels)
        stats = statistics(features[train], labels[train])
        grid = []
        for alpha in ALPHAS:
            clock = time.perf_counter()
            try:
                head = solve_head(stats, alpha)
                payload = serialize(model, head)
                before_forward = time.perf_counter()
                checked, score, _ = forward(raw[valid, :16], model_values(payload))
                require(np.array_equal(checked.view(np.uint32), features[valid].view(np.uint32)),
                        "VALIDATION_FEATURES_CHANGED")
                forward_seconds = time.perf_counter() - before_forward
                grid.append({"alpha": alpha, "valid": True, **metrics(score, labels[valid]),
                             **head["diagnostics"], "solve_seconds": head["seconds"],
                             "full_forward_seconds": forward_seconds,
                             "candidate_sha256": sha(payload),
                             "construction_validation_seconds": time.perf_counter() - clock})
            except (np.linalg.LinAlgError, RuntimeError) as error:
                if str(error) not in ("UNSTABLE_SOLVE", "NONFINITE_HEAD", "NONFINITE_F32_SERIALIZATION") \
                        and not isinstance(error, np.linalg.LinAlgError):
                    raise
                grid.append({"alpha": alpha, "valid": False, "error": str(error),
                             "construction_validation_seconds": time.perf_counter() - clock})
        eligible = [row for row in grid if row["valid"]]
        require(bool(eligible), "NO_VALID_ALPHA")
        best = max(eligible, key=lambda row: (row["correct"], -row["nll"], -row["brier"], row["alpha"]))
        selection_seconds = time.perf_counter() - phase
        phase = time.perf_counter()
        final_stats = statistics(features, labels)
        final = solve_head(final_stats, best["alpha"])
        payload = serialize(model, final)
        name = f"lda_{seed}"
        candidate_payloads[name] = payload
        for key in ("center", "scale"):
            geometry[name + "_" + key] = final_stats[key]
        for key in ("weight", "bias", "raw_weight", "raw_bias"):
            geometry[name + "_" + key] = final[key]
        patches[name] = head_record(model, payload)
        final_refit_seconds = time.perf_counter() - phase
        candidates.append({"name": name, "seed": seed, "alpha": best["alpha"],
                           "primary": seed == 17, "sha256": sha(payload),
                           "final_diagnostics": final["diagnostics"],
                           "final_refit_seconds": final_refit_seconds,
                           "final_class_counts": final_stats["counts"].tolist(),
                           "final_covariance_eigenvalues": final_stats["eigenvalues"].tolist(),
                           "final_tau": final_stats["tau"]})
        selections.append({"seed": seed, "fit_indices_sha256": array_sha(train),
                           "validation_indices_sha256": array_sha(valid),
                           "fitting_rows": len(train), "validation_rows": len(valid),
                           "statistics_seconds": stats["seconds"], "grid": grid,
                           "chosen_alpha": best["alpha"], "chosen_validation": best,
                           "selection_seconds_including_statistics": selection_seconds})
        print(json.dumps({"fit_seed": seed, "alpha": best["alpha"], "validation": {
            key: best[key] for key in ("accuracy", "nll", "brier")}}), flush=True)
    phase = time.perf_counter()
    certificate = representation_certificate(features, labels)
    certificate_seconds = time.perf_counter() - phase
    phase = time.perf_counter()
    run.mkdir(parents=True)
    (run / "candidates").mkdir()
    for name, payload in candidate_payloads.items():
        with (run / "candidates" / (name + ".bin")).open("xb") as stream:
            stream.write(payload)
    with (run / "fit_geometry.npz").open("xb") as stream:
        np.savez(stream, **geometry)
    write_json(run / "edit_domains.json", patches)
    fit_receipt = {
        "schema": "hepta.pen.lda-fit.v1", "finished_at_utc": now(), "identity": identity,
        "selections": selections, "candidates": candidates,
        "representation_certificate": certificate,
        "official_test_labels_read_by_fit": False, "gradient_steps": 0,
        "statistical_learning_performed": True,
        "timing": {"imports_seconds": IMPORT_SECONDS, "source_verification_seconds": source_seconds,
                   "training_feature_replay_seconds": feature_seconds,
                   "representation_certificate_seconds": certificate_seconds,
                   "candidate_artifact_write_seconds": time.perf_counter() - phase,
                   "fit_process_seconds_before_receipt_write": time.perf_counter() - PROCESS_STARTED},
    }
    write_json(run / "fit_receipt.json", fit_receipt)
    artifacts = ["fit_geometry.npz", "edit_domains.json", "fit_receipt.json"] + [
        "candidates/" + name + ".bin" for name in candidate_payloads]
    seal = {"schema": "hepta.pen.lda-seal.v1", "sealed_at_utc": now(), "identity": identity,
            "artifacts_sha256": {name: sha((run / name).read_bytes()) for name in artifacts},
            "candidates": [{"name": item["name"], "sha256": item["sha256"],
                            "alpha": item["alpha"], "primary": item["primary"]} for item in candidates],
            "formal_test_evaluations_completed": 0}
    write_json(run / "candidate_seal.json", seal)
    print(json.dumps({"sealed": True, "seal_sha256": sha((run / "candidate_seal.json").read_bytes()),
                      "candidate_sha256": {name: sha(value) for name, value in candidate_payloads.items()}}),
          flush=True)


def paired(reference, candidate, labels):
    old, new = reference.argmax(axis=1) == labels, candidate.argmax(axis=1) == labels
    delta = new.astype(np.int8) - old.astype(np.int8)
    rng = np.random.default_rng(721)
    resampled = np.empty(2000)
    for index in range(2000):
        resampled[index] = delta[rng.integers(0, len(labels), len(labels))].mean()
    fixed, broken = int((~old & new).sum()), int((old & ~new).sum())
    return {"accuracy_delta": float(delta.mean()), "corrected_reference_errors": fixed,
            "broken_reference_correct": broken, "reference_correct_retention": float(new[old].mean()),
            "paired_bootstrap_95": np.quantile(resampled, [0.025, 0.975]).tolist(),
            "mcnemar_exact_p": float(binomtest(fixed, fixed + broken).pvalue) if fixed + broken else 1.0}


def arithmetic_drift(reference, other):
    delta = other.astype(float) - reference.astype(float)
    centered = delta - delta.mean(axis=1)[:, None]
    return {"argmax_disagreements": int((other.argmax(axis=1) != reference.argmax(axis=1)).sum()),
            "maximum_absolute_logit_difference": float(np.abs(delta).max()),
            "mean_absolute_logit_difference": float(np.abs(delta).mean()),
            "maximum_absolute_class_centered_logit_difference": float(np.abs(centered).max())}


def evaluate(source, run):
    phase = time.perf_counter()
    seal_bytes = (run / "candidate_seal.json").read_bytes()
    seal = json.loads(seal_bytes)
    model, archive, forward, identity = sources(source)
    for key, value in identity.items():
        require(seal["identity"][key] == value, "SEALED_RUNTIME_OR_INPUT_CHANGED:" + key)
    for name, expected in seal["artifacts_sha256"].items():
        require(sha((run / name).read_bytes()) == expected, "SEALED_ARTIFACT_CHANGED:" + name)
    payloads = {"original": model}
    for name, (filename, expected) in COMPARATORS.items():
        payload = (source / "candidates" / filename).read_bytes()
        require(sha(payload) == expected and payload[:PREFIX] == model[:PREFIX], "COMPARATOR_CHANGED")
        payloads[name] = payload
    for item in seal["candidates"]:
        payload = (run / "candidates" / (item["name"] + ".bin")).read_bytes()
        require(sha(payload) == item["sha256"] and payload[:PREFIX] == model[:PREFIX], "CANDIDATE_CHANGED")
        payloads[item["name"]] = payload
    source_seconds = time.perf_counter() - phase
    write_json(run / "test_access_started.json", {
        "started_at_utc": now(), "candidate_seal_sha256": sha(seal_bytes),
        "plan_sha256": PLAN_SHA, "formal_test_invocation": 1,
        "prior_official_test_exposure_disclosed": True})
    phase = time.perf_counter()
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        raw_bytes = zipped.read("pendigits.tes")
    raw = np.loadtxt(io.BytesIO(raw_bytes), delimiter=",", dtype=np.uint8)
    require(raw.shape == (3498, 17), "TEST_SHAPE_CHANGED")
    labels = raw[:, -1]
    with np.load(source / "features.npz") as cache:
        expected_features = cache["test_x"].copy()
        require(np.array_equal(cache["test_y"], labels), "TEST_LABEL_CACHE_CHANGED")
    test_loading_seconds = time.perf_counter() - phase
    scores, features, forward_times, model_metrics = {}, None, {}, {}
    metric_seconds = 0.0
    for name, payload in payloads.items():
        phase = time.perf_counter()
        current_features, score, events = forward(raw[:, :16], model_values(payload))
        forward_times[name] = time.perf_counter() - phase
        require(np.array_equal(current_features.view(np.uint32), expected_features.view(np.uint32)),
                "TEST_ENCODER_FEATURES_CHANGED")
        features = current_features
        if name == "original":
            packet = b"PENLOG01" + struct.pack("<I", len(raw))
            packet += b"".join(struct.pack("<BH10f", int(np.argmax(s)), int(e), *s)
                               for s, e in zip(score, events))
            require(sha(packet) == REFERENCE_SHA, "BASELINE_REFERENCE_NOT_BYTE_EXACT")
        scores[name] = score.astype(float)
        phase = time.perf_counter()
        model_metrics[name] = metrics(score, labels)
        metric_seconds += time.perf_counter() - phase
    phase = time.perf_counter()
    comparisons, arithmetic = {}, {}
    with np.load(run / "fit_geometry.npz") as geometry:
        for item in seal["candidates"]:
            name = item["name"]
            center, scale = geometry[name + "_center"], geometry[name + "_scale"]
            ideal = ((features.astype(float) - center) / scale) @ geometry[name + "_weight"] + geometry[name + "_bias"]
            raw_f64 = features.astype(float) @ geometry[name + "_raw_weight"].T + geometry[name + "_raw_bias"]
            values = model_values(payloads[name])
            serialized_f64 = features.astype(float) @ values[2174:2654].reshape(10, 48).T + values[2654:]
            arithmetic[name] = {
                "standardized_f64": metrics(ideal, labels), "raw_f64": metrics(raw_f64, labels),
                "serialized_parameters_f64_accumulation": metrics(serialized_f64, labels),
                "actual_full_f32": model_metrics[name],
                "raw_transform_vs_standardized": arithmetic_drift(ideal, raw_f64),
                "parameter_quantization_vs_raw_f64": arithmetic_drift(raw_f64, serialized_f64),
                "f32_execution_vs_serialized_f64": arithmetic_drift(serialized_f64, scores[name]),
                "total_actual_f32_vs_standardized_f64": arithmetic_drift(ideal, scores[name]),
            }
            comparisons[name] = {reference: paired(scores[reference], scores[name], labels)
                                 for reference in ("original", "ce")}
    diagnostics_seconds = time.perf_counter() - phase
    result = {
        "schema": "hepta.pen.lda-evaluation.v1", "finished_at_utc": now(),
        "candidate_seal_sha256": sha(seal_bytes), "plan_sha256": PLAN_SHA,
        "identity": identity, "test_member_sha256": sha(raw_bytes), "test_rows": len(raw),
        "test_features_sha256": array_sha(features), "baseline_full_output_sha256": REFERENCE_SHA,
        "metrics": model_metrics, "paired_comparisons": comparisons, "arithmetic": arithmetic,
        "primary_candidate": "lda_17", "selected_after_test": False,
        "formal_test_invocations": 1, "fresh_blind_cohort": False,
        "gradients_or_fitting_during_evaluation": False, "model_adopted": False,
        "realized_profit_claimed": False, "rust_or_gpu_candidate_execution_claimed": False,
        "timing": {"imports_seconds": IMPORT_SECONDS, "source_verification_seconds": source_seconds,
                   "test_loading_seconds": test_loading_seconds, "full_forward_seconds": forward_times,
                   "model_metrics_seconds": metric_seconds,
                   "arithmetic_and_paired_statistics_seconds": diagnostics_seconds,
                   "evaluation_process_seconds_before_receipt_write": time.perf_counter() - PROCESS_STARTED},
    }
    write_json(run / "evaluation.json", result)
    print(json.dumps({"formal_evaluation_complete": True, "primary_candidate": "lda_17",
                      "metrics": {name: {key: value[key] for key in ("correct", "accuracy", "nll", "brier")}
                                  for name, value in model_metrics.items()}}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("fit", "evaluate"))
    parser.add_argument("--source-directory", type=Path, required=True)
    parser.add_argument("--run-directory", type=Path, default=ROOT / "run")
    args = parser.parse_args()
    if args.operation == "fit":
        fit(args.source_directory.resolve(), args.run_directory.resolve())
    else:
        evaluate(args.source_directory.resolve(), args.run_directory.resolve())


if __name__ == "__main__":
    main()
