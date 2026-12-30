"""Retrospective fixed-budget editing of an actual cached Laya scorer.

All 32 rows have historical TRAIN and selection exposure. No test-set or
trading-return claim is made. Only the final scorer A tensor is edited;
upstream features and its rank-one B tensor are held fixed. NumPy CPU
arithmetic is separately checked against captured native F32 logits.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import time


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def stable_hash(path):
    path = Path(path)
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    after = path.stat()
    need((before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_ino, after.st_size, after.st_mtime_ns), "SOURCE_CHANGED_DURING_HASH")
    return digest.hexdigest()


def parse_tensor_ranges(raw):
    need(len(raw) >= 8, "HEADER_REQUIRED")
    length = struct.unpack("<Q", raw[:8])[0]
    need(0 < length <= 65536 and length + 8 <= len(raw), "HEADER_BOUND")
    header = json.loads(raw[8:8 + length])
    ranges = {}
    cursor = 0
    for name, item in sorted(header.items(), key=lambda x: x[1]["data_offsets"][0]):
        lo, hi = item["data_offsets"]
        need(item["dtype"] == "F32" and lo == cursor and
             hi - lo == math.prod(item["shape"]) * 4, "F32_CONTIGUOUS_LAYOUT")
        ranges[name] = (8 + length + lo, 8 + length + hi, item["shape"])
        cursor = hi
    need(cursor + 8 + length == len(raw), "COMPLETE_PAYLOAD")
    return ranges


def run(args):
    import numpy as np
    started = time.perf_counter()
    cpu_started = time.process_time()
    root = args.learning_root
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    cap = root / "wsp-feature-capture-20261205-30796-v1/capture-v1"
    worker = cap / "worker"
    inputs_path = root / "wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json"
    inputs = read_json(inputs_path)
    features_raw = (worker / "FEATURES.json").read_bytes()
    need(sha(features_raw) == inputs["captured_features"]["sha256"], "FEATURE_MANIFEST_HASH")
    features = json.loads(features_raw)
    job = read_json(cap / "ORIGINAL_JOB.json")
    original = Path(job["output_directory"]) / "adapter.safetensors"
    raw = original.read_bytes()
    need(sha(raw) == "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0", "LATEST_CHILD_IDENTITY")
    manifest_raw = original.with_name("candidate.json").read_bytes()
    manifest = json.loads(manifest_raw)
    need(sha(manifest_raw) == "4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9", "CANDIDATE_MANIFEST_IDENTITY")
    need(manifest["adapter_sha256"] == sha(raw), "MANIFEST_ADAPTER_BINDING")
    ranges = parse_tensor_ranges(raw)
    target_name = "model.scorer.3.A"
    lo, hi, shape = ranges[target_name]
    need(shape == [1, 768], "READOUT_SHAPE")
    hashes = {"candidate_manifest": sha(manifest_raw), "candidate_adapter": sha(raw),
              "feature_manifest": sha(features_raw), "cpu_inputs": sha(inputs_path.read_bytes())}

    def captured(entry):
        path = worker / Path(entry["path"]).name
        value = path.read_bytes()
        need(len(value) == entry["bytes"] and sha(value) == entry["sha256"], "CAPTURE_BYTES_CHANGED")
        hashes[path.name] = sha(value)
        array = np.frombuffer(value, dtype="<f4").copy().reshape(entry["shape"])
        need(np.isfinite(array).all(), "FINITE_CAPTURE")
        return array

    tensors = features["child_scorer_tensors"]
    a = captured(tensors["3.A"]).reshape(-1)
    b = captured(tensors["3.B"]).reshape(())
    base = captured(tensors["3.base.weight"]).reshape(-1)
    bias = captured(tensors["3.base.bias"]).reshape(())
    captured_effective = captured(tensors["scorer.3.effective_f32"]).reshape(-1)
    need(raw[lo:hi] == a.tobytes(), "ACTUAL_ADAPTER_A_CAPTURE_MATCH")
    blo, bhi, _ = ranges["model.scorer.3.B"]
    need(raw[blo:bhi] == b.tobytes() and abs(float(b)) > 1e-12, "ACTUAL_NONZERO_B_CAPTURE_MATCH")
    h = np.concatenate([captured(r["child_scorer_3_input"]) for r in features["rows"]], axis=0)
    captured_logits = np.concatenate([captured(r["child_logits"]) for r in features["rows"]], axis=0)
    need(h.shape == (32, 7, 768) and captured_logits.shape == (32, 7), "FIXED_CAPTURE_SHAPES")
    targets = inputs["targets"]
    need(all(row["training_row_id"] == target["training_row_id"] for row, target in zip(features["rows"], targets)), "ROW_ID_ORDER")
    y = np.array([x["target_class"] for x in targets], dtype=np.int64)
    need(np.all((0 <= y) & (y < 7)), "CLASS_INDEX")
    receipt_by_id = {r["training_row_id"]: r for r in manifest["final_price_raw_forward_receipts"]}
    anchors = np.array([receipt_by_id[r["training_row_id"]]["anchor_ms"] for r in targets])
    chronological = np.argsort(anchors, kind="stable")
    need(len(set(anchors.tolist())) == 32, "UNIQUE_ANCHORS")
    base_manifest = read_json(Path(job["base_directory"]) / "base-manifest.json")
    base_file = Path(job["base_directory"]) / "model.safetensors"
    base_sha = stable_hash(base_file)
    need(base_sha == base_manifest["files"]["model.safetensors"]["sha256"], "BASE_CHECKPOINT_SHA")
    hashes["base_model"] = base_sha

    def forward(new_a):
        # Keep the two linear branches separate; do not silently replace LoRA
        # by a merged dot product. This is still a NumPy CPU replay.
        first = np.matmul(h, base) + bias
        second = np.matmul(h, new_a) * b
        return np.asarray(first + second, dtype=np.float32)

    baseline = forward(a)
    max_error = float(np.max(np.abs(baseline.astype(float) - captured_logits.astype(float))))
    need(max_error <= 2e-5, "CPU_BASELINE_ERROR_EXCEEDS_DECLARED_TOLERANCE")
    need(np.array_equal(baseline.argmax(1), captured_logits.argmax(1)), "CPU_BASELINE_ARGMAX_MISMATCH")
    w = np.asarray(base + b * a, dtype=np.float32)
    need(np.array_equal(w, captured_effective), "CAPTURED_EFFECTIVE_WEIGHT_MATCH")
    # The production norm limits refer to the historical parent, not to the
    # already-trained child. Budget the remaining head displacement inside
    # that original ball; a new ball around the child would loosen the gate.
    parent_tensors = features["parent_scorer_tensors"]
    parent_w = captured(parent_tensors["scorer.3.effective_f32"]).reshape(-1).astype(float)
    parent_w1 = captured(parent_tensors["scorer.1.effective_f32"]).astype(float)
    child_w1 = captured(tensors["scorer.1.effective_f32"]).astype(float)
    with base_file.open("rb") as handle:
        n = struct.unpack("<Q", handle.read(8))[0]
        base_header = json.loads(handle.read(n))
        entry = base_header["act_head.2.weight"]
        need(entry["dtype"] == "F16" and entry["shape"] == [2, 256], "ACT_BASE_SHAPE")
        handle.seek(8 + n + entry["data_offsets"][0])
        act_base = np.frombuffer(handle.read(1024), dtype="<f2").astype(np.float32).reshape(2, 256)
    alo, ahi, ashape = ranges["model.act_head.2.A"]
    clo, chi, cshape = ranges["model.act_head.2.B"]
    act_a = np.frombuffer(raw[alo:ahi], dtype="<f4").reshape(ashape)
    act_b = np.frombuffer(raw[clo:chi], dtype="<f4").reshape(cshape)
    act_child = act_base.copy()
    act_child[:, :64] += act_b @ act_a
    fixed_displacement_squared = float(np.sum((child_w1 - parent_w1) ** 2) +
                                       np.sum((act_child.astype(float) - act_base.astype(float)) ** 2))
    parent_global_squared = float(np.sum(parent_w1 ** 2) + np.sum(parent_w ** 2) +
                                  np.sum(act_base.astype(float) ** 2))
    global_squared_limit = 0.0025 ** 2 * parent_global_squared
    need(global_squared_limit >= fixed_displacement_squared, "FIXED_LAYERS_OVER_GLOBAL_BUDGET")
    head_profile_radius = 0.005 * float(np.linalg.norm(parent_w))
    head_global_radius = math.sqrt(global_squared_limit - fixed_displacement_squared)
    original_head_radius = min(head_profile_radius, head_global_radius)
    already_used = float(np.linalg.norm(w.astype(float) - parent_w))
    need(already_used < original_head_radius, "NO_REMAINING_PARENT_REFERENCED_HEAD_BUDGET")
    full_radius = original_head_radius - already_used
    radius = 0.99 * full_radius
    h64 = h.astype(np.float64)
    hc = h64 - h64.mean(axis=1, keepdims=True)
    original_centered = baseline.astype(float) - baseline.astype(float).mean(axis=1, keepdims=True)
    desired = np.eye(7, dtype=float)[y] - 1.0 / 7.0
    residual = desired - original_centered
    protocol = {
        "schema": "hepta.actual-laya-cached-child-ablation.v1", "historical_rows": 32,
        "all_rows_previously_exposed_to_training_and_selection": True,
        "heldout_claim": False, "full_exposure_ledger_proved": False,
        "parameter": target_name, "fixed_upstream": ["encoder", "head", "scorer.0", "scorer.1", "scorer.3.B"],
        "changing_PRICE_forbids_reuse_of_ACT_hidden": True, "ACT_evaluated": False,
        "NDU_or_trading_evaluated": False, "radius": radius, "remaining_radius": full_radius,
        "radius_fraction_of_remaining": 0.99,
        "original_parent_head_profile_radius": head_profile_radius,
        "original_parent_global_remaining_head_radius": head_global_radius,
        "child_already_used_head_radius": already_used, "seeds": [0, 1, 2, 3, 4],
        "gradient_steps": 512, "minibatch_rows": 8,
        "panels": ["all32_seen", "chronological16_fit16_replay_seen"],
        "gradient_objectives": ["centered_logit_square", "cross_entropy"],
        "direct_objective": "centered_logit_square",
        "protection": "first_four_chronological_fit_rows_centered_logits",
        "diagnostic_arms_outside_norm_budget": ["uniform", "train_prior", "temperature2", "temperature10", "sign_flip"],
        "selection": "all_predeclared_arms_retained_no_best_arm_promotion",
        "compute": "NumPy_CPU_only_cached_head_no_encoder_no_GPU", "source_sha256": stable_hash(Path(__file__)),
    }
    write_json(output / "PROTOCOL.public.json", protocol)

    def probabilities(logits):
        z = logits.astype(float)
        z -= z.max(axis=1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(axis=1, keepdims=True)

    def metrics(logits, ids, probs=None):
        p = probabilities(logits) if probs is None else probs
        ps = p[ids]
        correct = y[ids]
        z = logits.astype(float)[ids]
        z = z - z.max(axis=1, keepdims=True)
        loss = np.log(np.exp(z).sum(1)) - z[np.arange(len(ids)), correct]
        if probs is not None:
            loss = -np.log(ps[np.arange(len(ids)), correct])
        return {"n": len(ids), "hits": int(np.sum(ps.argmax(1) == correct)),
                "accuracy": float(np.mean(ps.argmax(1) == correct)), "ce": float(loss.mean()),
                "brier": float(np.mean(np.sum((ps - np.eye(7)[correct]) ** 2, axis=1))),
                "prediction_counts": np.bincount(ps.argmax(1), minlength=7).tolist()}

    def projector(protect):
        if not len(protect):
            return np.zeros((0, 768))
        _, singular, vt = np.linalg.svd(hc[protect].reshape(-1, 768), full_matrices=False)
        return vt[singular > max(1e-12, singular[0] * 1e-10)]

    def project(value, q):
        return value - (value @ q.T) @ q if len(q) else value

    def clip(value):
        norm = float(np.linalg.norm(value))
        return value * min(1.0, radius / norm) if norm else value

    def direct(fit, q):
        x = project(hc[fit].reshape(-1, 768), q)
        r = residual[fit].reshape(-1)
        u, singular, vt = np.linalg.svd(x, full_matrices=False)
        coeff = u.T @ r
        good = singular > singular[0] * 1e-12
        unconstrained = (coeff[good] / singular[good]) @ vt[good]
        if np.linalg.norm(unconstrained) <= radius:
            return unconstrained, {"lambda": 0.0, "svd_calls": 1, "bisections": 0}
        def solution(lam):
            return (singular * coeff / (singular * singular + lam)) @ vt
        upper = max(1.0, singular[0] ** 2)
        while np.linalg.norm(solution(upper)) > radius:
            upper *= 2
        lower = 0.0
        for _ in range(80):
            mid = (lower + upper) / 2
            if np.linalg.norm(solution(mid)) > radius:
                lower = mid
            else:
                upper = mid
        delta = solution(upper)
        stationarity = x.T @ (x @ delta - r) + upper * delta
        return delta, {"lambda": upper, "svd_calls": 1, "bisections": 80,
                       "stationarity_relative": float(np.linalg.norm(stationarity) / max(1.0, np.linalg.norm(x.T @ r)))}

    def train(fit, q, seed, loss, optimizer):
        rng = np.random.default_rng(seed)
        delta = np.zeros(768)
        first = np.zeros(768)
        second = np.zeros(768)
        # A shared norm-scaled step is fixed before observing any arm result.
        lr = radius / 20
        for step in range(1, 513):
            batch = rng.choice(fit, size=min(8, len(fit)), replace=False)
            if loss == "centered_logit_square":
                err = np.einsum("nkd,d->nk", hc[batch], delta) - residual[batch]
                gradient = np.einsum("nk,nkd->d", err, hc[batch]) / err.size
            else:
                z = baseline[batch].astype(float) + np.einsum("nkd,d->nk", h64[batch], delta)
                p = probabilities(z)
                p[np.arange(len(batch)), y[batch]] -= 1
                gradient = np.einsum("nk,nkd->d", p, h64[batch]) / len(batch)
            gradient = project(gradient, q)
            if optimizer == "adam":
                first = 0.9 * first + 0.1 * gradient
                second = 0.999 * second + 0.001 * gradient * gradient
                direction = (first / (1 - 0.9 ** step)) / (np.sqrt(second / (1 - 0.999 ** step)) + 1e-8)
            else:
                norm = np.linalg.norm(gradient)
                direction = gradient / max(norm, 1e-12)
            delta = clip(project(delta - lr * direction, q))
        return delta

    records = []
    private = []
    artifact_dir = output / "private_artifacts"
    artifact_dir.mkdir(mode=0o700)
    panels = [("all32_seen", np.arange(32), np.arange(32)),
              ("chronological16_fit16_replay_seen", chronological[:16], chronological[16:])]
    for panel, fit, replay in panels:
        protection = np.array([x for x in chronological if x in set(fit.tolist())][:4])
        for protected in (False, True):
            q = projector(protection if protected else [])
            suffix = "protected" if protected else "unprotected"
            arms = []
            tick = time.perf_counter()
            delta, solve = direct(fit, q)
            arms.append(("direct_trust_region", None, delta, time.perf_counter() - tick, solve))
            for loss in ("centered_logit_square", "cross_entropy"):
                for optimizer in ("adam", "normalized_sgd"):
                    for seed in range(5):
                        tick = time.perf_counter()
                        result = train(fit, q, seed, loss, optimizer)
                        arms.append((optimizer + "_" + loss, seed, result, time.perf_counter() - tick, {"gradient_steps": 512}))
            rng = np.random.default_rng(91)
            noise = project(rng.normal(size=768), q)
            noise *= np.linalg.norm(delta) / max(np.linalg.norm(noise), 1e-30)
            arms.append(("norm_matched_sham", 91, noise, 0.0, {"gradient_steps": 0}))
            arms.append(("unchanged", None, np.zeros(768), 0.0, {"gradient_steps": 0}))
            for method, seed, proposal, wall, meta in arms:
                candidate_a = np.asarray(a.astype(float) + proposal / float(b), dtype=np.float32)
                candidate_raw = raw[:lo] + candidate_a.tobytes() + raw[hi:]
                need(candidate_raw[:lo] == raw[:lo] and candidate_raw[hi:] == raw[hi:], "UNRELATED_BYTES_CHANGED")
                reconstructed = candidate_raw[:lo] + raw[lo:hi] + candidate_raw[hi:]
                need(reconstructed == raw, "INVERSE_BYTES_MISMATCH")
                actual_w = np.asarray(base + b * candidate_a, dtype=np.float32)
                actual_delta = actual_w.astype(float) - w.astype(float)
                total_head = actual_w.astype(float) - parent_w
                within = (float(np.linalg.norm(total_head)) <= head_profile_radius and
                          float(np.sum(total_head ** 2)) + fixed_displacement_squared <= global_squared_limit)
                need(within, "REPRESENTED_WEIGHT_NORM_OVER_BUDGET")
                logits = forward(candidate_a)
                centered = logits.astype(float) - logits.astype(float).mean(1, keepdims=True)
                preservation = float(np.max(np.abs((centered - original_centered)[protection])))
                residual_now = np.einsum("nkd,d->nk", hc[fit], actual_delta) - residual[fit]
                name = panel + "_" + suffix + "_" + method + ("_" + str(seed) if seed is not None else "")
                record = {"panel": panel, "protection": suffix, "method": method, "seed": seed,
                          "fit": metrics(logits, fit), "replay": metrics(logits, replay),
                          "centered_square_fit": float(np.mean(residual_now ** 2)),
                          "head_relative_l2": float(np.linalg.norm(actual_delta) / np.linalg.norm(w.astype(float))),
                          "total_head_relative_l2_from_historical_parent": float(np.linalg.norm(total_head) / np.linalg.norm(parent_w)),
                          "total_global_relative_l2_from_historical_parent": float(math.sqrt((np.sum(total_head ** 2) + fixed_displacement_squared) / parent_global_squared)),
                          "protected_max_centered_logit_delta": preservation,
                          "protection_basis_rank": len(q), "candidate_sha256": sha(candidate_raw),
                          "inverse_full_sha256": sha(reconstructed), "within_profile": within,
                          "proposal_wall_seconds": wall, **meta}
                records.append(record)
                (artifact_dir / (name + ".safetensors")).write_bytes(candidate_raw)
                private.append({"name": name, "logits": logits.tolist(), "candidate_sha256": sha(candidate_raw)})

    diagnostics = []
    for panel, fit, replay in panels:
        for name, logits in [("temperature2", baseline / 2), ("temperature10", baseline / 10), ("sign_flip", -baseline)]:
            diagnostics.append({"panel": panel, "method": name, "within_weight_budget": False,
                                "fit": metrics(logits, fit), "replay": metrics(logits, replay)})
        prior = (np.bincount(y[fit], minlength=7) + 0.5) / (len(fit) + 3.5)
        for name, p in [("uniform", np.ones(7) / 7), ("train_prior", prior)]:
            tiled = np.broadcast_to(p, (32, 7))
            diagnostics.append({"panel": panel, "method": name, "external_probability_control": True,
                                "fit": metrics(baseline, fit, tiled), "replay": metrics(baseline, replay, tiled)})

    # Real-arithmetic local reachability of the fixed captured head. This
    # identifies impossible repairs inside the declared norm ball; native
    # floating-point rounding is reported separately and is not proved here.
    pred = baseline.argmax(1)
    ratios = []
    for i in range(32):
        if pred[i] == y[i]:
            continue
        margin = float(baseline[i, pred[i]] - baseline[i, y[i]])
        difference = h64[i, pred[i]] - h64[i, y[i]]
        # Use the original parent ball to bound the best attainable true-vs-
        # predicted margin. Center the estimate on the original parent head.
        parent_margin = float(difference @ parent_w)
        bound = original_head_radius * float(np.linalg.norm(difference))
        ratios.append(parent_margin / bound if bound else 1e300)
    result = {"schema": protocol["schema"], "status": "COMPLETED_RETROSPECTIVE_ONLY",
              "input_hashes": hashes, "records": records, "diagnostic_controls": diagnostics,
              "cpu_replay": {"max_abs_logit_error_vs_captured": max_error,
                             "exact_logit_words": bool(np.array_equal(baseline, captured_logits)),
                             "argmax_matches": 32, "arithmetic": "NumPy_CPU_nested_F32"},
              "mechanism": {"wrong_rows": len(ratios), "wrong_rows_margin_over_bound": sum(x > 1 for x in ratios),
                            "minimum_margin_to_edit_bound_ratio": min(ratios) if ratios else None,
                            "bound_scope": "fixed-captured-features real-arithmetic head displacement",
                            "native_roundoff_bound_proved": False},
              "data_scope": {"rows": 32, "classes": np.bincount(y, minlength=7).tolist(),
                             "all_historical_TRAIN_and_selection_exposed": True,
                             "new_observations": 0, "unseen_pair_quality_evaluation_admitted": False,
                             "chronological_replay_is_retrospective_seen_data": True,
                             "chronological_split_gap_ms": int(anchors[chronological[16]] - anchors[chronological[15]])},
              "original_checkpoint_unchanged": original.read_bytes() == raw,
              "original_feature_manifest_unchanged": (worker / "FEATURES.json").read_bytes() == features_raw,
              "full_model_forwards": 0, "GPU_calls": 0, "activation_authority": False,
              "NDU_or_return_improvement_proved": False,
              "wall_seconds": time.perf_counter() - started,
              "cpu_seconds": time.process_time() - cpu_started,
              "numpy_version": np.__version__}
    need(result["original_checkpoint_unchanged"] and result["original_feature_manifest_unchanged"], "INPUT_MUTATION")
    write_json(output / "RESULT.public.json", result)
    write_json(output / "PRIVATE_PREDICTIONS.json", private)
    print(json.dumps({"status": result["status"], "rows": 32, "arms": len(records),
                      "cpu_replay": result["cpu_replay"], "mechanism": result["mechanism"],
                      "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
