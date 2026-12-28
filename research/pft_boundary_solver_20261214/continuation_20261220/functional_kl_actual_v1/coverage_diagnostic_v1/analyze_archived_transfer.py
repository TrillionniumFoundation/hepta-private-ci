#!/usr/bin/env python3
"""Read-only analysis of a completed, now exposed four-kappa experiment."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

import numpy as np
from threadpoolctl import threadpool_limits

RESULTS_SHA = "a24e332bf221a736ffb75d79a77c27380c94d3946d990aa13597cc63da4f1c84"
SOURCE_COMMIT = "d7fb3b6e42feeb627d45b7c5c96c590ca4bcd1d6"
SVD_RTOL = 1e-10
METRIC_ATOL = 1e-10
OUTPUT_LIMIT = 2 * 1024**2
PANELS = ("teacher", "protection", "calibration", "transfer")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_id(a):
    return {"shape": list(a.shape), "dtype": str(a.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}


def write_json_new(path, obj):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def within(root, relative):
    p = Path(relative)
    require(not p.is_absolute() and ".." not in p.parts, "unsafe input path")
    resolved = (root / p).resolve()
    require(resolved.is_relative_to(root.resolve()), "input outside root")
    return resolved


def read_bound_npz(root, record, hashes):
    path = within(root, record["path"])
    require(path.stat().st_size == record["bytes"], "size mismatch: " + str(path))
    require(digest(path) == record["sha256"], "hash mismatch: " + str(path))
    hashes[str(path)] = record["sha256"]
    with np.load(path, allow_pickle=False) as archive:
        require(set(archive.files) == set(record["arrays"]), "NPZ member set mismatch")
        arrays = {name: archive[name] for name in archive.files}
    for name, a in arrays.items():
        require(array_id(a) == record["arrays"][name], "member identity: " + name)
        require(a.dtype.kind in "fiub" and np.isfinite(a).all(), "nonfinite member")
    return arrays


def log_probs(z):
    x = z.astype(np.float64)
    m = x.max(axis=1, keepdims=True)
    return x - m - np.log(np.exp(x - m).sum(axis=1, keepdims=True))


def rowspace(a):
    _, s, vh = np.linalg.svd(a.astype(np.float64), full_matrices=False)
    threshold = SVD_RTOL * float(s[0]) if len(s) else 0.0
    rank = int(np.count_nonzero(s > threshold))
    basis = vh[:rank].T
    return basis, {"shape": list(a.shape), "rank": rank, "rtol": SVD_RTOL,
                   "absolute_threshold": threshold, "singular_values": s.tolist()}


def metrics(parent, candidate, labels):
    lp = log_probs(parent)
    lc = log_probs(candidate)
    p = np.exp(lp)
    rows = np.arange(len(labels))
    nll0 = -lp[rows, labels]
    nll1 = -lc[rows, labels]
    delta = candidate.astype(np.float64) - parent.astype(np.float64)
    kl = np.sum(p * (lp - lc), axis=1)
    alignment = delta[rows, labels] - np.sum(p * delta, axis=1)
    return {"parent_nll": nll0, "candidate_nll": nll1, "nll_change": nll1 - nll0,
            "forward_kl": kl, "label_alignment": alignment,
            "delta_norm2": np.sum(delta * delta, axis=1),
            "logit_drift": np.max(np.abs(delta), axis=1),
            "parent_top1": np.argmax(parent, axis=1),
            "candidate_top1": np.argmax(candidate, axis=1),
            "target_log_probability": lc[rows, labels]}


def run(inputs, output):
    started = time.perf_counter()
    cpu = time.process_time()
    source_hash_before = digest(__file__)
    report = {"schema": "pft.functional-kl.exposed-transfer-diagnostic.v1",
              "scope": "Read-only archived-array reconstruction and descriptive geometry.",
              "new_model_calls": 0, "new_solver_calls": 0, "new_parameter_fits": 0,
              "new_holdout_evaluation": False, "transfer_is_exposed_development": True,
              "population_generalization_claim": False,
              "new_hia_calls": 0, "new_physical_owner_jobs": 0,
              "original_scientific_success": False, "complete": False,
              "metric_atol_for_reconstruction_only": METRIC_ATOL,
              "checks": [], "arms": []}
    arrays_out = {}
    hashes = {}
    output.mkdir(parents=True, exist_ok=False)
    write_json_new(output / "STARTED.json",
                   {"source_sha256": source_hash_before, "pid": os.getpid(),
                    "input_root": str(inputs), "wall_start_unix": time.time()})

    def check(name, ok, observed=None):
        report["checks"].append({"name": name, "passed": bool(ok), "observed": observed})

    try:
        result_path = inputs / "RESULTS.json"
        require(digest(result_path) == RESULTS_SHA, "original result changed")
        hashes[str(result_path)] = RESULTS_SHA
        result = json.loads(result_path.read_text())
        require(result["source_commit"] == SOURCE_COMMIT, "wrong original source")
        require(result["complete"] and not result["scientific_success"], "wrong original outcome")
        require([a["kappa"] for a in result["arms"]] == [0, .1, 1, 10], "wrong arm order")
        require(result["primary_kappa"] == 10, "wrong original primary arm")
        design = read_bound_npz(inputs, result["design_evidence"], hashes)
        shared = read_bound_npz(inputs, result["shared_parent_evidence"], hashes)
        writable = shared["writable"]
        require(writable.shape == (28,) and len(np.unique(writable)) == 28, "writable identity")
        for panel, member in (("teacher", "hidden_f32"), ("protection", "protection_hidden_f32"),
                              ("calibration", "calibration_hidden_f32")):
            check("design_parent_words_" + panel,
                  np.array_equal(design[member].view(np.uint32),
                                 shared[panel + "_hidden"].view(np.uint32)))
        h = shared["teacher_hidden"].astype(np.float64)
        p = shared["protection_hidden"].astype(np.float64)
        r = shared["calibration_hidden"].astype(np.float64)
        x = shared["transfer_hidden"].astype(np.float64)
        anchor = np.concatenate((p, r), axis=0)
        basis, anchor_rank = rowspace(anchor)
        projector = basis @ basis.T
        report["geometry"] = {"anchor_P_R": anchor_rank,
                              "target_H": rowspace(h)[1],
                              "calibration_R": rowspace(r)[1],
                              "transfer_X": rowspace(x)[1], "residuals": {}}
        arrays_out["anchor_projector"] = projector
        for name, features in (("teacher", h), ("protection", p), ("calibration", r), ("transfer", x)):
            residual = features - features @ projector
            original_norm = np.linalg.norm(features, axis=1)
            residual_norm = np.linalg.norm(residual, axis=1)
            ratio = np.divide(residual_norm, original_norm, out=np.zeros_like(residual_norm),
                              where=original_norm > 0)
            arrays_out[name + "_anchor_residual"] = residual
            report["geometry"]["residuals"][name] = {
                "row_residual_norms": residual_norm.tolist(),
                "row_relative_residuals": ratio.tolist(),
                "relative_frobenius_residual": float(np.linalg.norm(residual) /
                                                   max(np.linalg.norm(features), np.finfo(float).tiny))}

        for index, arm in enumerate(result["arms"]):
            numeric = read_bound_npz(inputs, result["numerical_records"][index]["candidate"], hashes)
            evidence = read_bound_npz(inputs, arm["evidence"], hashes)
            require(np.array_equal(numeric["writable"], writable), "candidate writable order")
            require(np.array_equal(numeric["targets"], shared["targets"]), "candidate targets")
            require(array_id(numeric["update"]) == array_id(evidence["update"]), "update mismatch")
            old_rows = evidence["parent_rows"]
            planned_rows = evidence["installed_rows"]
            observed_rows = evidence["observed_writable_rows_before_restore"]
            rounded = (old_rows.astype(np.float64) + numeric["update"].T).astype(np.float32)
            prefix = "arm_%02d" % index
            check(prefix + "_planned_rounding_words",
                  np.array_equal(rounded.view(np.uint32), planned_rows.view(np.uint32)))
            check(prefix + "_actual_installed_words",
                  np.array_equal(planned_rows.view(np.uint32), observed_rows.view(np.uint32)))
            update = (observed_rows.astype(np.float64) - old_rows.astype(np.float64)).T
            inside = projector @ update
            outside = update - inside
            arrays_out[prefix + "_actual_update"] = update
            arrays_out[prefix + "_inside_update"] = inside
            arrays_out[prefix + "_outside_update"] = outside
            record = {"kappa": arm["kappa"], "panels": {},
                      "update_norm2": float(np.sum(update * update)),
                      "inside_update_norm2": float(np.sum(inside * inside)),
                      "outside_update_norm2": float(np.sum(outside * outside)),
                      "original_scientific_success": arm["scientific_success"]}
            check(prefix + "_installed_energy",
                  abs(.5 * float(np.sum(update * update)) - arm["installed_energy"]) <= METRIC_ATOL)
            for panel in PANELS:
                parent = shared[panel + "_logits"]
                features = shared[panel + "_hidden"].astype(np.float64)
                labels = shared[panel + "_labels"]
                candidate = parent.copy()
                candidate[:, writable] = evidence[panel + "_writable_logits"]
                check(prefix + "_" + panel + "_full_logits_identity",
                      array_id(candidate) == arm["encoding"][panel]["full_candidate"])
                calculated = metrics(parent, candidate, labels)
                comparison = arm[panel + "_comparison"]
                observed_mean = float(calculated["nll_change"].mean())
                observed_kl = float(calculated["forward_kl"].mean())
                for metric, expected in (
                    ("parent_nll", comparison["parent_mean_nll"]),
                    ("candidate_nll", comparison["candidate_mean_nll"]),
                    ("nll_change", comparison["mean_nll_change"]),
                    ("forward_kl", comparison["mean_forward_kl"])):
                    check(prefix + "_" + panel + "_" + metric,
                          abs(float(calculated[metric].mean()) - expected) <= METRIC_ATOL)
                check(prefix + "_" + panel + "_nll_vector",
                      float(np.max(np.abs(calculated["nll_change"] -
                                          np.asarray(comparison["nll_changes"])))) <= METRIC_ATOL)
                check(prefix + "_" + panel + "_kl_vector",
                      float(np.max(np.abs(calculated["forward_kl"] -
                                          np.asarray(comparison["forward_kl"])))) <= METRIC_ATOL)
                check(prefix + "_" + panel + "_kl_label_identity",
                      float(np.max(np.abs(calculated["nll_change"] -
                                          calculated["forward_kl"] +
                                          calculated["label_alignment"]))) <= METRIC_ATOL)
                actual_delta = candidate[:, writable].astype(np.float64) - parent[:, writable].astype(np.float64)
                proxy_delta = features @ update
                rounding_residual = actual_delta - proxy_delta
                delta_inside = features @ inside
                delta_outside = features @ outside
                residual_features = features - features @ projector
                check(prefix + "_" + panel + "_geometry_identity",
                      float(np.max(np.abs(delta_outside - residual_features @ update))) <= METRIC_ATOL)
                check(prefix + "_" + panel + "_component_sum",
                      float(np.max(np.abs(proxy_delta - delta_inside - delta_outside))) <= METRIC_ATOL)
                inside_norm2 = np.sum(delta_inside * delta_inside, axis=1)
                outside_norm2 = np.sum(delta_outside * delta_outside, axis=1)
                twice_inside_outside = 2 * np.sum(delta_inside * delta_outside, axis=1)
                rounding_norm2 = np.sum(rounding_residual * rounding_residual, axis=1)
                twice_proxy_rounding = 2 * np.sum(proxy_delta * rounding_residual, axis=1)
                twice_inside_rounding = 2 * np.sum(delta_inside * rounding_residual, axis=1)
                twice_outside_rounding = 2 * np.sum(delta_outside * rounding_residual, axis=1)
                full_norm2 = (inside_norm2 + outside_norm2 + twice_inside_outside
                              + rounding_norm2 + twice_proxy_rounding)
                fully_split_norm2 = (inside_norm2 + outside_norm2 + rounding_norm2
                                    + twice_inside_outside + twice_inside_rounding
                                    + twice_outside_rounding)
                full_error = calculated["delta_norm2"] - full_norm2
                fully_split_error = calculated["delta_norm2"] - fully_split_norm2
                rounding_cross_error = (twice_proxy_rounding - twice_inside_rounding
                                        - twice_outside_rounding)
                full_coordinate_error = actual_delta - delta_inside - delta_outside - rounding_residual
                check(prefix + "_" + panel + "_actual_three_component_identity",
                      float(np.max(np.abs(full_coordinate_error))) <= METRIC_ATOL,
                      float(np.max(np.abs(full_coordinate_error))))
                check(prefix + "_" + panel + "_rounding_cross_identity",
                      float(np.max(np.abs(rounding_cross_error))) <= METRIC_ATOL,
                      float(np.max(np.abs(rounding_cross_error))))
                check(prefix + "_" + panel + "_full_squared_norm_identity",
                      float(np.max(np.abs(full_error))) <= METRIC_ATOL,
                      float(np.max(np.abs(full_error))))
                check(prefix + "_" + panel + "_fully_split_squared_norm_identity",
                      float(np.max(np.abs(fully_split_error))) <= METRIC_ATOL,
                      float(np.max(np.abs(fully_split_error))))
                decomposition_rows = {
                    "inside_norm2": inside_norm2, "outside_norm2": outside_norm2,
                    "twice_inside_outside_cross": twice_inside_outside,
                    "rounding_norm2": rounding_norm2,
                    "twice_proxy_rounding_cross": twice_proxy_rounding,
                    "twice_inside_rounding_cross": twice_inside_rounding,
                    "twice_outside_rounding_cross": twice_outside_rounding,
                    "full_decomposition_norm2": full_norm2,
                    "fully_split_decomposition_norm2": fully_split_norm2,
                    "full_decomposition_error": full_error,
                    "fully_split_decomposition_error": fully_split_error,
                    "rounding_cross_error": rounding_cross_error}
                for key, value in decomposition_rows.items():
                    arrays_out[prefix + "_" + panel + "_" + key] = value
                check(prefix + "_" + panel + "_pointwise_kl_upper",
                      bool(np.all(calculated["forward_kl"] <= .25 * calculated["delta_norm2"] + METRIC_ATOL)))
                check(prefix + "_" + panel + "_pointwise_nll_upper",
                      bool(np.all(np.abs(calculated["nll_change"]) <=
                                  np.sqrt(2 * calculated["delta_norm2"]) + METRIC_ATOL)))
                for key, a in calculated.items():
                    arrays_out[prefix + "_" + panel + "_" + key] = a
                arrays_out[prefix + "_" + panel + "_proxy_delta"] = proxy_delta
                arrays_out[prefix + "_" + panel + "_inside_delta"] = delta_inside
                arrays_out[prefix + "_" + panel + "_outside_delta"] = delta_outside
                arrays_out[prefix + "_" + panel + "_rounding_residual"] = rounding_residual
                record["panels"][panel] = {
                    "mean_nll_change": observed_mean, "mean_forward_kl": observed_kl,
                    "mean_label_alignment": float(calculated["label_alignment"].mean()),
                    "top1_changes": int(np.count_nonzero(calculated["parent_top1"] != calculated["candidate_top1"])),
                    "actual_mean_delta_norm2": float(calculated["delta_norm2"].mean()),
                    "proxy_mean_delta_norm2": float(np.mean(np.sum(proxy_delta**2, axis=1))),
                    "inside_mean_delta_norm2": float(np.mean(np.sum(delta_inside**2, axis=1))),
                    "outside_mean_delta_norm2": float(np.mean(np.sum(delta_outside**2, axis=1))),
                    "twice_cross_mean": float(twice_inside_outside.mean()),
                    "mean_rounding_norm2": float(rounding_norm2.mean()),
                    "twice_proxy_rounding_cross_mean": float(twice_proxy_rounding.mean()),
                    "twice_inside_rounding_cross_mean": float(twice_inside_rounding.mean()),
                    "twice_outside_rounding_cross_mean": float(twice_outside_rounding.mean()),
                    "mean_full_decomposition_norm2": float(full_norm2.mean()),
                    "mean_fully_split_decomposition_norm2": float(fully_split_norm2.mean()),
                    "max_abs_full_decomposition_error": float(np.max(np.abs(full_error))),
                    "max_abs_fully_split_decomposition_error": float(np.max(np.abs(fully_split_error))),
                    "max_abs_rounding_cross_error": float(np.max(np.abs(rounding_cross_error))),
                    "max_abs_rounding_residual": float(np.max(np.abs(rounding_residual))),
                    "mean_rounding_residual_infinity_norm": float(np.mean(np.max(np.abs(rounding_residual), axis=1))),
                    "mean_nll_absolute_bound": float(np.mean(np.sqrt(2 * calculated["delta_norm2"]))),
                    "mean_kl_quadratic_bound": float(.25 * calculated["delta_norm2"].mean()),
                    "component_norms_are_not_causal_attribution_or_nonnegative_fractions": True}
                if panel == "teacher":
                    log_path = float(calculated["target_log_probability"].sum())
                    probability = math.exp(log_path)
                    check(prefix + "_strict_path_probability", probability >= .95, probability)
                    check(prefix + "_strict_path_log_probability", log_path >= math.log(.95), log_path)
                    check(prefix + "_path_reconstruction",
                          abs(probability - arm["teacher"]["teacher_path_probability"]) <= METRIC_ATOL)
                if panel == "transfer":
                    check(prefix + "_original_failure_preserved",
                          observed_mean > .01 and not arm["transfer_mean_nll_guard_passed"]
                          and not arm["scientific_success"], observed_mean)
            report["arms"].append(record)

        require(sum(a.nbytes for a in arrays_out.values()) <= OUTPUT_LIMIT - 512 * 1024,
                "derived evidence exceeds fixed output budget")
        data_path = output / "DIAGNOSTIC_ARRAYS.npz"
        with data_path.open("xb") as f:
            np.savez_compressed(f, **arrays_out)
            f.flush()
            os.fsync(f.fileno())
        report["derived_arrays"] = {"path": data_path.name, "bytes": data_path.stat().st_size,
                                   "sha256": digest(data_path),
                                   "arrays": {k: array_id(v) for k, v in arrays_out.items()}}
        report["complete"] = True
    except BaseException as error:
        report["error_type"] = type(error).__name__
        report["error"] = str(error)
        report["traceback"] = traceback.format_exc()
    finally:
        report["input_hashes_before"] = hashes
        final_hashes = {}
        for name, expected in hashes.items():
            try:
                actual = digest(name)
                final_hashes[name] = actual
                check("input_unchanged:" + name, actual == expected)
            except BaseException as error:
                final_hashes[name] = {"error": str(error)}
                check("input_unchanged:" + name, False, str(error))
        report["input_hashes_after"] = final_hashes
        report["source_sha256_before"] = source_hash_before
        try:
            report["source_sha256"] = digest(__file__)
            check("source_unchanged", report["source_sha256"] == source_hash_before)
        except BaseException as error:
            report["source_sha256"] = None
            report["source_final_read_error"] = {
                "type": type(error).__name__, "message": str(error),
                "traceback": traceback.format_exc()}
            check("source_unchanged", False, report["source_final_read_error"])
        report["wall_seconds"] = time.perf_counter() - started
        report["process_cpu_seconds"] = time.process_time() - cpu
        report["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["environment"] = {"python": sys.version.split()[0], "numpy": np.__version__,
                                 "blas_thread_limit": 1}
        report["all_checks_passed"] = bool(report["complete"]) and all(
            c["passed"] for c in report["checks"])
        report["check_count"] = len(report["checks"])
        report["failed_checks"] = [c["name"] for c in report["checks"] if not c["passed"]]
        write_json_new(output / "RESULTS.json", report)
        used = sum(p.stat().st_size for p in output.iterdir() if p.is_file())
        write_json_new(output / "FINISHED.json",
                       {"all_checks_passed": report["all_checks_passed"],
                        "results_sha256": digest(output / "RESULTS.json"),
                        "output_bytes_before_finished": used,
                        "output_budget_bytes": OUTPUT_LIMIT,
                        "output_budget_passed": used + 4096 <= OUTPUT_LIMIT,
                        "wall_finish_unix": time.time()})
    print(json.dumps({"complete": report["complete"],
                      "all_checks_passed": report["all_checks_passed"],
                      "failed_checks": report["failed_checks"],
                      "wall_seconds": report["wall_seconds"]}, allow_nan=False))
    return 0 if report["all_checks_passed"] and used + 4096 <= OUTPUT_LIMIT else 2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(args.inputs.resolve() != args.output.resolve(), "output cannot be input")
    require(not args.output.resolve().is_relative_to(args.inputs.resolve()),
            "diagnostic output must be outside frozen actual input tree")
    with threadpool_limits(limits=1):
        return run(args.inputs.resolve(), args.output.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
