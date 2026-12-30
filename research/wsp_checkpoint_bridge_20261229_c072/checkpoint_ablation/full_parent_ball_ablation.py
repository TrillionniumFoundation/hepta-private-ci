"""Full-parent-ball follow-up of an actual cached Laya scorer.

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
    binding = read_json(args.binding_audit)
    need(binding["status"] == "PASS_BINDING_ONLY", "SUPPLEMENTAL_BINDING_AUDIT_REQUIRED")
    need(all(item["passed"] for item in binding["checks"]), "AUDIT_CHECKS_PASSED")
    need(binding["hashes"]["child_adapter"] == sha(raw) and binding["hashes"]["feature_manifest"] == sha(features_raw), "AUDIT_INPUTS_MATCH")
    need(binding["hashes"]["child_manifest"] == sha(manifest_raw) and
         binding["hashes"]["cpu_inputs"] == sha(inputs_path.read_bytes()) and
         binding["hashes"]["original_job"] == sha((cap/"ORIGINAL_JOB.json").read_bytes()), "AUDIT_IDENTITY_CHAIN")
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
    need(binding["base_model_digest_from_92_arm_verified_read"] == base_sha, "AUDIT_BASE_MODEL_MATCH")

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

    protocol = {
        "schema": "hepta.actual-laya-full-parent-ball-ablation.v1",
        "historical_rows": 32, "all_rows_previously_TRAIN_and_selection_exposed": True,
        "parameter": target_name, "fixed_upstream_and_B": True,
        "arms": 24, "protection": "first_four_chronological_seen_rows_centered_logits",
        "methods_per_protection": {"direct_guarded_ball": 1, "normalized_sgd_centered_logit_square": 5,
                                   "normalized_sgd_cross_entropy": 5, "unchanged": 1},
        "seeds": list(range(5)), "gradient_steps": 512, "minibatch_rows": 8,
        "gradient_initialization": "delta=0,u=P*e (actual unchanged child)",
        "full_affine_geometry": "delta=-P*e+u; P*u=u; ||u||<=sqrt(R^2-||(I-P)*e||^2)",
        "projection": "-P*e + clip_Rguard(P*v+P*e)",
        "rounding_guard_relative_radius": 1e-6,
        "rounding_guard_is_proved_F32_error_bound": False,
        "protected_absolute_centered_logit_tolerance": 2e-6,
        "protected_tolerance_is_proved_rounding_bound": False,
        "all_direct_and_gradient_candidates_share_same_guarded_geometry": True,
        "full_unshrunk_continuous_reference_separate_from_candidate": True,
        "per_layer_relative_l2_limit": 0.005, "global_relative_l2_limit": 0.0025,
        "radius_reference": "historical_parent_actual_merged_F32_weights",
        "actual_rounded_head_and_global_limits_rechecked": True,
        "rejected_arms_retained_no_retries_or_radius_tuning": True,
        "evaluation": "all32_seen_raw_PRICE_only",
        "ACT_evaluated": False, "NDU_or_trading_evaluated": False,
        "full_model_forwards": 0, "GPU_calls": 0,
        "source_sha256": stable_hash(Path(__file__)),
        "binding_audit_sha256": stable_hash(args.binding_audit),
    }
    write_json(output / "PROTOCOL.public.json", protocol)
    fit = np.arange(32)
    protected_rows = chronological[:4]
    e = w.astype(float) - parent_w

    def clip_sphere(vector, limit):
        length = float(np.linalg.norm(vector))
        return vector * min(1.0, limit / length) if length else vector

    def public_values(value):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, dict):
            return {key: public_values(item) for key, item in value.items()}
        if isinstance(value, list):
            return [public_values(item) for item in value]
        return value

    def shifted_direct(q, pe, limit):
        x = project(hc.reshape(-1, 768), q)
        shifted = residual.reshape(-1) + x @ pe
        u, singular, vt = np.linalg.svd(x, full_matrices=False)
        coeff = u.T @ shifted
        good = singular > singular[0] * 1e-12
        unconstrained = (coeff[good] / singular[good]) @ vt[good]
        lam = 0.0
        if np.linalg.norm(unconstrained) <= limit:
            optimum = unconstrained
            iterations = 0
        else:
            def solution(value):
                return (singular * coeff / (singular * singular + value)) @ vt
            upper = max(1.0, singular[0] ** 2)
            while np.linalg.norm(solution(upper)) > limit:
                upper *= 2
            lower = 0.0
            for _ in range(80):
                mid = (lower + upper) / 2
                if np.linalg.norm(solution(mid)) > limit:
                    lower = mid
                else:
                    upper = mid
            optimum = solution(upper)
            lam = upper
            iterations = 80
        delta = -pe + optimum
        stationarity = x.T @ (x @ optimum - shifted) + lam * optimum
        return delta, {"lambda": lam, "svd_calls": 1, "bisections": iterations,
                       "stationarity_relative": float(np.linalg.norm(stationarity) / max(1.0, np.linalg.norm(x.T @ shifted))),
                       "continuous_centered_square_fit": float(np.mean((hc.reshape(-1, 768) @ delta-residual.reshape(-1)) ** 2)),
                       "continuous_affine_u_norm": float(np.linalg.norm(optimum))}

    def gradient_train(q, pe, limit, seed, objective):
        rng = np.random.default_rng(seed)
        delta = np.zeros(768)
        lr = limit / 20
        for _ in range(512):
            batch = rng.choice(fit, size=8, replace=False)
            if objective == "centered_logit_square":
                error = np.einsum("nkd,d->nk", hc[batch], delta) - residual[batch]
                gradient = np.einsum("nk,nkd->d", error, hc[batch]) / error.size
            else:
                logits = baseline[batch].astype(float) + np.einsum("nkd,d->nk", h64[batch], delta)
                error = probabilities(logits)
                error[np.arange(len(batch)), y[batch]] -= 1
                gradient = np.einsum("nk,nkd->d", error, h64[batch]) / len(batch)
            gradient = project(gradient, q)
            direction = gradient / max(float(np.linalg.norm(gradient)), 1e-12)
            proposal = delta - lr * direction
            delta = -pe + clip_sphere(project(proposal, q) + pe, limit)
        return delta

    artifact_dir = output / "private_artifacts"
    artifact_dir.mkdir(mode=0o700)
    records = []
    references = []
    geometries = []
    for protected in (False, True):
        q = projector(protected_rows if protected else [])
        pe = project(e, q)
        orthogonal = e - pe
        sphere_squared = original_head_radius ** 2 - float(np.sum(orthogonal ** 2))
        need(sphere_squared > 0, "EMPTY_PROTECTED_PARENT_SPHERE")
        full_limit = math.sqrt(sphere_squared)
        guarded_limit = (1.0 - 1e-6) * full_limit
        need(np.linalg.norm(pe) <= guarded_limit, "UNCHANGED_CHILD_OUTSIDE_PREDECLARED_GUARD")
        suffix = "protected" if protected else "unprotected"
        geometries.append({"protection": suffix, "projector_row_rank": len(q),
                           "original_parent_R": original_head_radius, "affine_sphere_R": full_limit,
                           "guarded_affine_R": guarded_limit, "initial_u0_norm": float(np.linalg.norm(pe)),
                           "orthogonal_child_displacement_norm": float(np.linalg.norm(orthogonal)),
                           "unchanged_child_guarded_feasible": True})
        tick = time.perf_counter()
        reference, reference_meta = shifted_direct(q, pe, full_limit)
        references.append({"protection": suffix, "status": "CONTINUOUS_FULL_PARENT_REFERENCE_NOT_WRITTEN",
                           "wall_seconds": time.perf_counter()-tick,
                           "parent_distance_norm": float(np.linalg.norm(e+reference)),
                           "centered_protection_constraint_max": float(np.max(np.abs(hc[protected_rows] @ reference))),
                           **reference_meta})
        tick = time.perf_counter()
        delta, meta = shifted_direct(q, pe, guarded_limit)
        arms = [("direct_guarded_ball", None, delta, time.perf_counter()-tick, meta)]
        for objective in ("centered_logit_square", "cross_entropy"):
            for seed in range(5):
                tick = time.perf_counter()
                delta = gradient_train(q, pe, guarded_limit, seed, objective)
                arms.append(("normalized_sgd_"+objective, seed, delta, time.perf_counter()-tick, {"gradient_steps": 512}))
        arms.append(("unchanged", None, np.zeros(768), 0.0, {"gradient_steps": 0}))
        for method, seed, proposal, wall, meta in arms:
            need(np.linalg.norm(proposal+pe) <= guarded_limit+1e-12, "F64_PROPOSAL_OUTSIDE_AFFINE_GUARD")
            candidate_a = np.asarray(a.astype(float) + proposal / float(b), dtype=np.float32)
            candidate_raw = raw[:lo] + candidate_a.tobytes() + raw[hi:]
            inverse = candidate_raw[:lo] + raw[lo:hi] + candidate_raw[hi:]
            need(inverse == raw and candidate_raw[:lo] == raw[:lo] and candidate_raw[hi:] == raw[hi:], "INVERSE_OR_UNRELATED_BYTES")
            actual_w = np.asarray(base+b*candidate_a, dtype=np.float32)
            actual_delta = actual_w.astype(float)-w.astype(float)
            total_head = actual_w.astype(float)-parent_w
            head_relative = float(np.linalg.norm(total_head)/np.linalg.norm(parent_w))
            global_relative = math.sqrt((float(np.sum(total_head**2))+fixed_displacement_squared)/parent_global_squared)
            within = head_relative <= 0.005 and global_relative <= 0.0025
            logits = forward(candidate_a)
            centered = logits.astype(float)-logits.astype(float).mean(1,keepdims=True)
            empirical_protection = float(np.max(np.abs((centered-original_centered)[protected_rows])))
            finite = bool(np.isfinite(candidate_a).all() and np.isfinite(actual_w).all() and np.isfinite(logits).all())
            protection_pass = (not protected) or empirical_protection <= 2e-6
            accepted = finite and within and protection_pass
            status = ("REJECTED_NONFINITE" if not finite else "REJECTED_ROUNDED_PARENT_BUDGET" if not within else
                      "REJECTED_ROUNDED_PROTECTION_DRIFT" if not protection_pass else "ACCEPTED_ISOLATED_ONLY")
            name = suffix+"_"+method+("_"+str(seed) if seed is not None else "")
            (artifact_dir/(name+".safetensors")).write_bytes(candidate_raw)
            records.append(public_values({"protection": suffix, "method": method, "seed": seed, "status": status,
                            "metrics": metrics(logits, fit) if finite else None, "within_profile": within,
                            "finite_candidate": finite, "protection_gate_passed": protection_pass, "accepted": accepted,
                            "total_head_relative_l2_from_historical_parent": head_relative,
                            "total_global_relative_l2_from_historical_parent": global_relative,
                            "protected_max_centered_logit_delta": empirical_protection,
                            "F64_protection_constraint_max": float(np.max(np.abs(hc[protected_rows] @ proposal))),
                            "continuous_centered_square_fit": float(np.mean((hc.reshape(-1,768) @ proposal-residual.reshape(-1))**2)),
                            "represented_centered_square_fit": float(np.mean((hc.reshape(-1,768) @ actual_delta-residual.reshape(-1))**2)),
                            "actual_minus_continuous_weight_l2": float(np.linalg.norm(actual_delta-proposal)),
                            "F64_proposal_parent_distance": float(np.linalg.norm(e+proposal)),
                            "F64_affine_u_norm": float(np.linalg.norm(proposal+pe)),
                            "candidate_sha256": sha(candidate_raw), "inverse_full_sha256": sha(inverse),
                            "proposal_wall_seconds": wall, **meta}))
    result = {"schema": protocol["schema"], "status": "COMPLETED_RETROSPECTIVE_ONLY",
              "records": records, "continuous_unshrunk_full_parent_references": references,
              "geometries": geometries, "input_hashes": hashes,
              "binding_audit_sha256": protocol["binding_audit_sha256"],
              "accepted_arms": sum(r["accepted"] for r in records),
              "rejected_arms": sum(not r["accepted"] for r in records),
              "baseline_replay_max_logit_error": max_error,
              "all32_historical_TRAIN_and_selection_exposed": True,
              "new_observations": 0, "full_model_forwards": 0, "GPU_calls": 0,
              "activation_authority": False, "NDU_or_return_improvement_proved": False,
              "original_checkpoint_unchanged": original.read_bytes() == raw,
              "original_feature_manifest_unchanged": (worker/"FEATURES.json").read_bytes() == features_raw,
              "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu_started,
              "numpy_version": np.__version__}
    need(len(records) == 24 and result["original_checkpoint_unchanged"] and result["original_feature_manifest_unchanged"], "OUTPUT_OR_SOURCE_INVARIANT")
    write_json(output/"RESULT.public.json", result)
    print(json.dumps({"status": result["status"], "arms": len(records), "accepted": result["accepted_arms"],
                      "rejected": result["rejected_arms"], "wall_seconds": result["wall_seconds"],
                      "cpu_seconds": result["cpu_seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--binding-audit", type=Path, required=True)
    run(parser.parse_args())

