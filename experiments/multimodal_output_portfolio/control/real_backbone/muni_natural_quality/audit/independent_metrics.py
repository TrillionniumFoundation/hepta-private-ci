#!/usr/bin/env python3
"""Independent NumPy replay, no production metric/model/sampler import."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
N, D = 8, 768
FLOW_SEEDS = (1011101, 1011102, 1011103)
STEPS = (1, 7, 25)
POSTERIORS = ("mean", "sampled")
CONTEXTS = ("matched", "cyclic_shift_1")

def logical_sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def finite_shape(a, shape, name):
    a = np.asarray(a)
    if a.shape != shape or not np.isfinite(a).all():
        raise AssertionError((name, a.shape, shape, "nonfinite or wrong geometry"))
    return a

def independent_metrics(generated, target, target_raw, original_mean, original_std):
    """F64 arithmetic; zero norms yield undefined cosines and failed retrieval."""
    x = finite_shape(generated, (N, D), "generated").astype(np.float64)
    f = finite_shape(target, (N, D), "target").astype(np.float64)
    g = finite_shape(target_raw, (N, D), "target_raw").astype(np.float64)
    m = finite_shape(original_mean, (1, D), "original_mean").astype(np.float64)
    s = finite_shape(original_std, (1, D), "original_std").astype(np.float64)
    if not (s > 0).all():
        raise AssertionError("Nonpositive original standard deviation")
    raw = x * s + m
    mse = np.sum((x - f) ** 2, axis=1) / D
    standard_norm = np.sqrt(np.sum(x * x, axis=1))
    raw_norm = np.sqrt(np.sum(raw * raw, axis=1))
    target_raw_norm = np.sqrt(np.sum(g * g, axis=1))
    valid = (raw_norm > 0) & np.isfinite(raw_norm)
    target_valid = (target_raw_norm > 0) & np.isfinite(target_raw_norm)
    gallery = np.full((N, N), np.nan, dtype=np.float64)
    for i in range(N):
        for j in range(N):
            if valid[i] and target_valid[j]:
                gallery[i, j] = np.dot(raw[i], g[j]) / (raw_norm[i] * target_raw_norm[j])
    ranking = np.empty((N, N), dtype=np.int64)
    target_rank = np.full(N, N + 1, dtype=np.int64)
    shifted_rank = np.full(N, N + 1, dtype=np.int64)
    for i in range(N):
        ranking[i] = sorted(range(N), key=lambda j: (
            -float(gallery[i, j]) if np.isfinite(gallery[i, j]) else float("inf"), j))
        if valid[i] and target_valid[i]:
            target_rank[i] = int(np.flatnonzero(ranking[i] == i)[0]) + 1
        shifted = (i + 1) % N
        if valid[i] and target_valid[shifted]:
            shifted_rank[i] = int(np.flatnonzero(ranking[i] == shifted)[0]) + 1
    valid_target = valid & target_valid
    reciprocal = np.zeros(N, dtype=np.float64)
    reciprocal[valid_target] = 1. / target_rank[valid_target]
    return {
        "standardized": x, "raw": raw, "mse": mse,
        "standardized_norm": standard_norm, "raw_norm": raw_norm,
        "target_raw_norm": target_raw_norm, "cosine_valid": valid_target,
        "gallery_cosine": gallery, "gallery_ranking": ranking,
        "raw_target_cosine": gallery[np.arange(N), np.arange(N)],
        "target_rank": target_rank, "shifted_context_rank": shifted_rank,
        "recall_at_1": ((target_rank <= 1) & valid_target).astype(np.float64),
        "recall_at_3": ((target_rank <= 3) & valid_target).astype(np.float64),
        "reciprocal_rank": reciprocal,
    }

def independent_paired(matched, shifted):
    return {
        "mse_reduction": shifted["mse"] - matched["mse"],
        "raw_target_cosine_gain": matched["raw_target_cosine"] - shifted["raw_target_cosine"],
        "recall_at_1_gain": matched["recall_at_1"] - shifted["recall_at_1"],
        "recall_at_3_gain": matched["recall_at_3"] - shifted["recall_at_3"],
        "reciprocal_rank_gain": matched["reciprocal_rank"] - shifted["reciprocal_rank"],
    }

def independent_cost():
    patch = (224 // 14) ** 2 * 1024 * 3 * 14 * 14
    projections_mlp = 24 * 12 * 257 * 1024 ** 2
    attention = 24 * 2 * 257 ** 2 * 1024
    image = patch + projections_mlp + attention + 1024 * 768
    half_flow_calls = len(FLOW_SEEDS) * len(POSTERIORS) * len(CONTEXTS) * sum(STEPS)
    flow = half_flow_calls * N * (69206016 + 68026368)
    encoder = N * 29884416
    gallery = (36 * N + 5 * N) * N * D
    return {
        "clip_per_image": image, "clip_batch": N * image,
        "encoder_batch": encoder, "flow_batch_nfe": 2 * half_flow_calls,
        "flow_sample_nfe": 2 * half_flow_calls * N,
        "flow_dense_mac": flow, "neural_dense_mac": N * image + encoder + flow,
        "gallery_dense_mac": gallery,
        "total_counted_dense_mac": N * image + encoder + flow + gallery,
    }

def check_manifest(root):
    root = Path(root).resolve()
    manifest_path = root / "artifact-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    names = set()
    total = 0
    for row in manifest["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in names:
            raise AssertionError("Manifest path escape/duplicate")
        path = root / relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise AssertionError("Manifest member is not a local regular file")
        data = path.read_bytes()
        if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise AssertionError("Manifest size/SHA mismatch: " + str(relative))
        names.add(str(relative))
        total += len(data)
    present = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if present != names | {"artifact-manifest.json"}:
        raise AssertionError("Unmanifested or missing scientific artifact")
    return {"members": len(names), "member_bytes": total,
            "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "manifest_complete": manifest.get("complete")}

def fixture_checks():
    g = np.zeros((N, D), dtype=np.float64)
    g[np.arange(N), np.arange(N)] = np.arange(1., N + 1)
    mean, std = np.zeros((1, D)), np.ones((1, D))
    own = independent_metrics(g, g, g, mean, std)
    assert np.array_equal(own["target_rank"], np.ones(N, dtype=np.int64))
    assert np.array_equal(own["mse"], np.zeros(N))
    assert np.array_equal(own["reciprocal_rank"], np.ones(N))
    roll = independent_metrics(g[(np.arange(N) + 1) % N], g, g, mean, std)
    assert np.array_equal(roll["shifted_context_rank"], np.ones(N, dtype=np.int64))
    assert np.array_equal(roll["recall_at_1"], np.zeros(N))
    zero = independent_metrics(np.zeros_like(g), g, g, mean, std)
    assert not zero["cosine_valid"].any()
    assert np.isnan(zero["gallery_cosine"]).all()
    assert np.array_equal(zero["recall_at_3"], np.zeros(N))
    assert np.array_equal(zero["reciprocal_rank"], np.zeros(N))
    tied = np.ones((N, D))
    ties = independent_metrics(tied, tied, tied, mean, std)
    assert np.array_equal(ties["gallery_ranking"], np.tile(np.arange(N), (N, 1)))
    assert np.array_equal(ties["target_rank"], np.arange(1, N + 1))
    effect = independent_paired(own, roll)
    assert np.array_equal(effect["recall_at_1_gain"], np.ones(N))
    assert (effect["mse_reduction"] > 0).all()
    c = independent_cost()
    assert c["clip_per_image"] == 81012768768
    assert c["flow_batch_nfe"] == 792 and c["flow_sample_nfe"] == 6336
    assert c["flow_dense_mac"] == 434752192512
    assert c["neural_dense_mac"] == 1083093417984
    assert c["total_counted_dense_mac"] == 1083095433216
    return {"complete": True, "scope": "definition fixtures only; no natural output consumed",
            "fixtures": ["identity", "cyclic_context_identity", "zero_norm_failure",
                         "stable_ties", "paired_direction", "independent_dense_cost"],
            "cost": c}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--manifest-root")
    args = parser.parse_args()
    if args.self_test:
        print(json.dumps(fixture_checks(), sort_keys=True))
    if args.manifest_root:
        print(json.dumps(check_manifest(args.manifest_root), sort_keys=True))
