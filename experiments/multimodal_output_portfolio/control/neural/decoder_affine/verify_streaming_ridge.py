#!/usr/bin/env python3
"""Independent full-row LAPACK witnesses for the streaming direct decoder fit."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(module, x, target, w0, b0, slices):
    moments = module.Moments(target.shape[1])
    start = 0
    for count in slices:
        moments.add(x[:, start:start + count], target[start:start + count])
        start += count
    assert start == len(target)
    _, _, stats, arrays = moments.solve(w0, b0)
    full_x = x.reshape(-1, 24).astype("float64")
    full_target = np.tile(target, (21, 1))
    mx, mt = full_x.mean(0), full_target.mean(0)
    centered_x, centered_t = full_x - mx, full_target - mt
    gram = centered_x.T @ centered_x / len(full_x) + .001 * np.eye(24)
    residual = full_target - full_x @ w0.astype("float64").T - b0
    centered_r = residual - residual.mean(0)
    rhs = centered_x.T @ centered_r / len(full_x)
    delta = np.linalg.solve(gram, rhs)
    expected_w = w0.astype("float64").T + delta
    expected_b = mt - mx @ expected_w
    error_w = float(np.max(np.abs(arrays["new_weight_float64"].T - expected_w)))
    error_b = float(np.max(np.abs(arrays["new_bias_float64"] - expected_b)))
    assert max(error_w, error_b) < 1e-9
    assert np.max(np.abs(arrays["sum_xt"] - full_x.T @ full_target)) < 1e-9
    actual_error = full_x @ expected_w + expected_b - full_target
    direct_objective = float(np.square(actual_error).sum() / len(full_x) + .001 * np.square(delta).sum())
    objective_error = abs(direct_objective - stats["objectives"]["solved_float64"]["objective"])
    assert objective_error < 1e-9
    assert stats["cpu_dense_contractions"]["streaming_gram_mac"] == len(full_x) * 24 ** 2
    assert stats["cpu_dense_contractions"]["streaming_cross_mac"] == len(target) * 24 * target.shape[1]
    return {"requests": len(target), "path_rows": len(full_x), "output_dim": target.shape[1],
            "maximum_weight_error_vs_full_row_lapack": error_w,
            "maximum_bias_error_vs_full_row_lapack": error_b,
            "objective_error_vs_full_row_residuals": objective_error,
            "normal_equation_residual": stats["maximum_normal_equation_residual"]}, arrays


def verify(source):
    spec = importlib.util.spec_from_file_location("tested_streaming", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rng = np.random.default_rng(960913)
    cases = []
    for label, rank in (("full_rank", 24), ("rank_deficient", 5)):
        x = (rng.normal(size=(21, 29, rank)) @ rng.normal(size=(rank, 24))).astype("float32")
        target = rng.normal(size=(29, 7))
        w0, b0 = rng.normal(size=(7, 24)).astype("float32"), rng.normal(size=7).astype("float32")
        result, arrays = check(module, x, target, w0, b0, (9, 7, 13))
        cases.append({"case": label, **result})
        shifted, shifted_arrays = check(module, x, target + 3.25, w0, b0, (29,))
        assert np.max(np.abs(arrays["new_weight_float64"] - shifted_arrays["new_weight_float64"])) < 1e-9
        assert np.max(np.abs(shifted_arrays["new_bias_float64"] - arrays["new_bias_float64"] - 3.25)) < 1e-9
        doubled = module.Moments(7)
        doubled.add(x, target)
        doubled.add(x, target)
        _, _, repeated_stats, repeated_arrays = doubled.solve(w0, b0)
        assert np.max(np.abs(repeated_arrays["new_weight_float64"] - arrays["new_weight_float64"])) < 1e-9
    x = np.ones((21, 11, 24), dtype="float32")
    target = rng.normal(size=(11, 3))
    w0, b0 = rng.normal(size=(3, 24)).astype("float32"), rng.normal(size=3).astype("float32")
    result, arrays = check(module, x, target, w0, b0, (4, 7))
    assert np.max(np.abs(arrays["new_weight_float64"] - w0.astype("float64"))) < 1e-9
    assert np.max(np.abs(arrays["new_bias_float64"] - target.mean(0) + arrays["new_weight_float64"].sum(1))) < 1e-12
    cases.append({"case": "constant_feature_prior_weight_and_free_intercept", **result})
    return {"schema": "decoder-streaming-ridge-witness-v1", "complete": True,
            "streaming_source_sha256": sha(source), "verifier_sha256": sha(Path(__file__)),
            "numpy": np.__version__, "cases": cases,
            "target_translation_invariance": True, "dataset_repetition_invariance": True,
            "scope": "CPU synthetic numeric verification only; not actual frozen-model data, GPU execution or semantic benefit."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = verify(Path(args.source))
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": result["complete"], "cases": result["cases"]}))
