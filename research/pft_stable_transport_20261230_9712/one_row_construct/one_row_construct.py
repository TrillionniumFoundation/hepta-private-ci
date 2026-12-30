"""One fixed base-row interpolation study; private shadow, no production writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time
import numpy as np
import scipy
from scipy.special import ndtr
CHOICES = ("largest_positive_head", "most_negative_head")
PROFILES = ("float32", "float16")
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def array_sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
def cost(t):
    u = resource.getrusage(resource.RUSAGE_SELF)
    return {"wall_seconds_after_import": time.perf_counter()-t,
            "cpu_user_seconds": u.ru_utime, "cpu_system_seconds": u.ru_stime, "peak_rss_kib": u.ru_maxrss}
def f64(value, name):
    if np.iscomplexobj(value): raise ValueError(name + " must be real")
    a = np.asarray(value, dtype=np.float64)
    if not np.isfinite(a).all(): raise ValueError(name + " must be finite")
    return a
def gelu(x): return x * ndtr(x)
def choose_rows(head):
    w = f64(head, "head")
    if w.ndim != 1 or w.size < 5: raise ValueError("head must be a vector with a row >= 4")
    indices = np.arange(4, w.size)
    positive, negative = indices[w[4:] > 0], indices[w[4:] < 0]
    return [(CHOICES[0], int(positive[np.argmax(w[positive])]) if positive.size else None),
            (CHOICES[1], int(negative[np.argmin(w[negative])]) if negative.size else None)]
def factorize(h):
    h = f64(h, "H1")
    if h.ndim != 2 or min(h.shape) == 0 or h.shape[0] > h.shape[1]:
        raise ValueError("H1 must be a nonempty wide matrix")
    u, s, vt = np.linalg.svd(h, full_matrices=False)
    cutoff = np.finfo(np.float64).eps * max(h.shape) * s[0]
    if not np.isfinite(s).all() or not np.all(s > cutoff): raise ValueError("full_row_rank_guard_failed")
    return u, s, vt
def minimum_delta(factors, rhs):
    u, s, vt = factors
    rhs = f64(rhs, "rhs")
    if rhs.shape != (s.size,): raise ValueError("rhs shape mismatch")
    return vt.T @ ((u.T @ rhs) / s)
def invert_positive(y):
    y = f64(y, "activation target")
    if np.any(y <= 0): raise ValueError("activation target must be positive")
    with np.errstate(over="ignore"): lo, hi = y.copy(), 2*y
    if not np.isfinite(hi).all(): raise ValueError("positive_inverse_bracket_overflow")
    initial_low, initial_high = gelu(lo)-y, gelu(hi)-y
    if np.any(initial_low > 0) or np.any(initial_high < 0): raise ValueError("floating_initial_bracket_check_failed")
    for _ in range(64):
        mid = lo + (hi-lo)*0.5
        below = gelu(mid) < y
        lo, hi = np.where(below, mid, lo), np.where(below, hi, mid)
    low, high = gelu(lo)-y, gelu(hi)-y
    if np.any(low > 0) or np.any(high < 0): raise ValueError("floating_final_bracket_check_failed")
    z = lo + (hi-lo)*0.5
    return z, {"initial_lower_residual": initial_low, "initial_upper_residual": initial_high,
               "final_lower_residual": low, "final_upper_residual": high, "final_width": hi-lo}

def construct(h, zrow, logits, targets, coefficient, factors):
    h, zrow, logits, targets = [f64(x, n) for x, n in
        [(h, "H1"), (zrow, "zrow"), (logits, "logits"), (targets, "targets")]]
    w = float(coefficient)
    if not np.isfinite(w) or w == 0: raise ValueError("selected head coefficient must be nonzero finite")
    if h.ndim != 3 or zrow.shape != h.shape[:2] or logits.shape != zrow.shape or targets.shape != zrow.shape:
        raise ValueError("group/candidate shape mismatch")
    if not np.all(np.exp(targets) > 0): raise ValueError("targets must represent positive probabilities")
    c = logits - w*gelu(zrow)
    shifted = c-targets
    gauge = np.max(shifted, axis=1)+abs(w) if w > 0 else np.min(shifted, axis=1)-abs(w)
    y = (targets + gauge[:, None] - c)/w
    zstar, bracket = invert_positive(y)
    delta = minimum_delta(factors, (zstar-zrow).reshape(-1))
    residual = h.reshape(-1, h.shape[-1]) @ delta - (zstar-zrow).reshape(-1)
    return {"delta": delta, "gauge": gauge, "y": y, "zstar": zstar, **bracket}, {
        "minimum_computed_y": float(np.min(y)), "computed_y_ge_one": bool(np.all(y >= 1)),
        "positive_computed_y": bool(np.all(y > 0)), "bisection_iterations": 64,
        "floating_bracket_checks_passed": True, "interval_bound": False,
        "inverse_max_abs_residual": float(np.max(np.abs(gelu(zstar)-y))),
        "preactivation_max_abs_residual": float(np.max(np.abs(residual))),
        "minimum_norm_scope": "selected gauge and selected positive branch preactivation targets"}

def reference(data, row_index=None, row=None):
    w1 = data["base_w1"].copy()
    if row_index is not None: w1[row_index] = row
    z = data["h1"] @ w1.T + data["base_b1"]
    z[..., :4] += (data["h1"] @ data["a1"].T) @ data["b1"].T
    hidden = gelu(z)
    logits = hidden @ data["base_w3"] + data["base_b3"][0]
    logits += ((hidden @ data["a3"].T) @ data["b3"].T)[..., 0]
    return z, logits

def metrics(logits, targets, slots):
    logits = f64(logits, "logits"); targets = f64(targets, "targets")
    shifted = logits-logits.max(axis=1, keepdims=True)
    logp = shifted-np.log(np.exp(shifted).sum(axis=1, keepdims=True)); p = np.exp(logp)
    centered = lambda x: x-x.mean(axis=1, keepdims=True)
    difference = centered(logits)-centered(targets)
    return {"centered_logit_max_abs_residual": float(np.max(np.abs(difference))),
            "centered_logit_relative_residual": float(np.linalg.norm(difference)/max(np.linalg.norm(centered(targets)), np.finfo(float).tiny)),
            "probability_max_abs_residual": float(np.max(np.abs(p-np.exp(targets)))),
            "probability_relative_residual": float(np.linalg.norm(p-np.exp(targets))/np.linalg.norm(np.exp(targets))),
            "target_probabilities": p[np.arange(len(slots)), slots].tolist(),
            "mean_target_nll": float(-logp[np.arange(len(slots)), slots].mean()),
            "argmax_slots": logits.argmax(axis=1).tolist(),
            "correct_groups": int(np.sum(logits.argmax(axis=1) == slots)), "group_count": len(slots)}

def identities(args, load=True):
    if sha(args.protocol) != args.protocol_sha256 or sha(args.source_manifest) != args.source_manifest_sha256:
        raise ValueError("frozen protocol/source manifest mismatch")
    protocol = json.loads(args.protocol.read_text()); sm = json.loads(args.source_manifest.read_text())
    listed = set()
    for item in sm["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts: raise ValueError("unsafe source manifest path")
        p = args.source_root/item["path"]; listed.add(p.resolve())
        if p.is_symlink() or p.stat().st_size != item["bytes"] or sha(p) != item["sha256"]:
            raise ValueError("frozen source file mismatch")
    if Path(__file__).resolve() not in listed: raise ValueError("executing source is not sealed")
    if sha(args.inputs) != protocol["input_sha256"] or sha(args.input_manifest) != protocol["input_manifest_sha256"]:
        raise ValueError("frozen input mismatch")
    manifest = json.loads(args.input_manifest.read_text())
    if not load: return protocol, manifest, None
    with np.load(args.inputs, allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    if set(data) != set(manifest["arrays"]): raise ValueError("array coverage mismatch")
    for key, a in data.items():
        expected = manifest["arrays"][key]
        if list(a.shape) != expected["shape"] or str(a.dtype) != expected["dtype"] or array_sha(a) != expected["sha256"]:
            raise ValueError("bound array mismatch: "+key)
        if not np.isfinite(a).all(): raise ValueError("nonfinite bound input")
    if data["h1"].shape != (6, 7, 768) or data["base_w1"].shape != (768, 768):
        raise ValueError("original scorer shape mismatch")
    if not np.array_equal(data["head"], data["base_w3"]+(data["b3"] @ data["a3"]).reshape(-1)):
        raise ValueError("physical head binding mismatch")
    return protocol, manifest, data

def update_norms(data, j, row):
    original = data["base_w1"][j]
    physical = data["base_w1"].copy(); physical[:4] += data["b1"] @ data["a1"]
    change = float(np.linalg.norm(row.astype(np.float64)-original))
    scales = [float(np.linalg.norm(original)), float(np.linalg.norm(physical)), float(data["body_scale"])]
    relative = [change/s if s > 0 else None for s in scales]
    return {"row_update_frobenius_norm": change, "relative_to_original_row": relative[0],
            "relative_to_original_full_physical_body": relative[1],
            "relative_to_previous_four_row_scale": relative[2], "reference_norms": scales, "radius_constraint": None}

def build(args, protocol, data, started):
    out = args.out; out.mkdir(parents=True, exist_ok=True)
    paths = [out/x for x in ("ONE_ROW_CONSTRUCTION_RESULTS.json", "ONE_ROW_CANDIDATES.private.npz", "ONE_ROW_CONSTRUCTION_SEAL.json", "ONE_ROW_CANDIDATE_MANIFEST.json")]
    if any(p.exists() for p in paths): raise ValueError("preserve existing construction outputs")
    z0, f0 = reference(data); h, head = data["h1"], data["head"]
    records, constructions, arrays = [], [], {}
    try: factors = factorize(h.reshape(-1, h.shape[-1])); rank_error = None
    except Exception as error: factors, rank_error = None, str(error)
    for choice, j in choose_rows(head):
        common = {"choice": choice, "row_index": j}
        if j is None or rank_error is not None:
            reason = "missing_sign" if j is None else rank_error
            constructions.append({**common, "status": "unavailable", "reason": reason})
            records.extend({**common, "id": choice+"_"+p, "profile": p, "status": "unavailable", "reason": reason} for p in PROFILES)
            continue
        try:
            values, checks = construct(h, z0[..., j], f0, data["targets"], head[j], factors)
            row64 = data["base_w1"][j] + values["delta"]
            if not np.isfinite(row64).all(): raise ValueError("nonfinite constructed absolute row")
            for key, value in values.items(): arrays[choice+"__"+key] = value
            for key, value in [("row_index", np.array(j, dtype=np.int64)), ("new_row64", row64),
                ("original_row_f64", data["base_w1"][j]), ("original_row_f32", data["base_w1"][j].astype(np.float32)),
                ("original_row_f16", data["base_w1"][j].astype(np.float16))]: arrays[choice+"__"+key] = value
            _, ideal = reference(data, j, row64)
            constructions.append({**common, "status": "constructed", **checks,
                "f64_metrics": metrics(ideal, data["targets"], data["target_slots"]), **update_norms(data, j, row64)})
        except Exception as error:
            constructions.append({**common, "status": "construction_failed", "error": str(error)})
            records.extend({**common, "id": choice+"_"+p, "profile": p, "status": "construction_failed", "error": str(error)} for p in PROFILES)
            continue
        for profile in PROFILES:
            cid = choice+"_"+profile
            rec = {**common, "id": cid, "profile": profile, "status": "stored",
                "stored_row_npz_key": cid+"__stored_row", "reloaded_f32_npz_key": cid+"__reloaded_f32",
                "original_f32_npz_key": choice+"__original_row_f32",
                "original_f32_sha256": array_sha(data["base_w1"][j].astype(np.float32))}
            try:
                with np.errstate(over="ignore", invalid="ignore"): stored = row64.astype(profile)
                reloaded = stored.astype(np.float32)
                arrays[rec["stored_row_npz_key"]], arrays[rec["reloaded_f32_npz_key"]] = stored, reloaded
                rec.update(storage_dtype=str(stored.dtype), row_shape=list(stored.shape), stored_row_bytes=stored.nbytes,
                    stored_row_sha256=array_sha(stored), reloaded_f32_sha256=array_sha(reloaded),
                    stored_finite=bool(np.isfinite(stored).all()))
                if rec["stored_finite"]:
                    zs, fs = reference(data, j, stored.astype(np.float64))
                    arrays[cid+"__stored_f64_logits"] = fs
                    rec.update(f64_metrics=metrics(fs, data["targets"], data["target_slots"]),
                        stored_preactivation_max_abs_residual=float(np.max(np.abs(zs[..., j]-values["zstar"]))),
                        other_base_rows_unchanged=True, biases_and_lora_unchanged=True, **update_norms(data, j, stored))
                else: rec.update(status="storage_nonfinite", reason="absolute row storage overflow; no clipping")
            except Exception as error: rec.update(status="storage_failed", error=str(error))
            records.append(rec)
    identities(args, load=False)
    result = {"schema": "hepta.one_row.construction.v1", "complete": len(records) == 4,
        "input_sha256": protocol["input_sha256"], "protocol_sha256": args.protocol_sha256,
        "source_manifest_sha256": args.source_manifest_sha256, "constructions": constructions, "records": records,
        "rank_guard_passed": rank_error is None, "rank_error": rank_error,
        "singular_values": factors[1].tolist() if factors is not None else None,
        "baseline_f64_metrics": metrics(f0, data["targets"], data["target_slots"]),
        "input_and_sources_unchanged": True, "winner_selected": False, "production_writes": 0,
        "rounded_reference_is_not_exact_real_graph_bound": True,
        "numpy": np.__version__, "scipy": scipy.__version__, "python": platform.python_version(), "cost": cost(started)}
    save(paths[0], result)
    np.savez_compressed(paths[1], **arrays); paths[1].chmod(0o600)
    names = ["id", "choice", "row_index", "profile", "status", "storage_dtype", "row_shape", "stored_row_npz_key", "stored_row_sha256", "reloaded_f32_npz_key", "reloaded_f32_sha256", "original_f32_npz_key", "original_f32_sha256"]
    save(paths[3], {"schema": "hepta.one_row.candidate_rows.v1", "candidate_archive_sha256": sha(paths[1]),
        "profiles": [{key: r.get(key) for key in names} for r in records]})
    save(paths[2], {"schema": "hepta.one_row.construction_seal.v1",
        "input_sha256": protocol["input_sha256"], "protocol_sha256": args.protocol_sha256,
        "source_manifest_sha256": args.source_manifest_sha256, "results_sha256": sha(paths[0]),
        "candidate_archive_sha256": sha(paths[1]), "candidate_manifest_sha256": sha(paths[3]), "planned_profiles": 4})
    print(json.dumps({"complete": result["complete"], "results_sha256": sha(paths[0]),
                      "candidate_archive_sha256": sha(paths[1]), "seal_sha256": sha(paths[2]), "cost": result["cost"]}))

def native(args, protocol, data, started):
    import torch
    from torch.nn import functional as f
    if str(torch.__version__) != "2.13.0+cpu" or torch.version.cuda is not None or torch.version.hip is not None:
        raise ValueError("original Torch CPU profile required")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1: torch.set_num_interop_threads(1)
    if sha(args.construction_seal) != args.construction_seal_sha256: raise ValueError("construction seal mismatch")
    seal = json.loads(args.construction_seal.read_text())
    for key, expected in [("input_sha256", protocol["input_sha256"]), ("protocol_sha256", args.protocol_sha256),
                          ("source_manifest_sha256", args.source_manifest_sha256)]:
        if seal[key] != expected: raise ValueError("construction seal binding mismatch")
    fit_dir = args.construction_seal.parent
    rp, cp = fit_dir/"ONE_ROW_CONSTRUCTION_RESULTS.json", fit_dir/"ONE_ROW_CANDIDATES.private.npz"
    if sha(rp) != seal["results_sha256"] or sha(cp) != seal["candidate_archive_sha256"]:
        raise ValueError("construction outputs changed")
    if sha(fit_dir/"ONE_ROW_CANDIDATE_MANIFEST.json") != seal["candidate_manifest_sha256"]:
        raise ValueError("public candidate manifest changed")
    fit = json.loads(rp.read_text())
    expected_ids = [c+"_"+p for c in CHOICES for p in PROFILES]
    if not fit["complete"] or [r["id"] for r in fit["records"]] != expected_ids: raise ValueError("profile coverage changed")
    with np.load(cp, allow_pickle=False) as a: candidates = {k: a[k].copy() for k in a.files}
    args.out.mkdir(parents=True, exist_ok=True)
    output, private = args.out/"ONE_ROW_NATIVE_RESULTS.json", args.out/"ONE_ROW_NATIVE_ARRAYS.private.npz"
    if output.exists() or private.exists(): raise ValueError("preserve existing native outputs")
    tensor = lambda x: torch.from_numpy(np.array(x, dtype=np.float32, copy=True, order="C"))
    fixed = {k: tensor(data[k]) for k in ["base_ln_weight", "base_ln_bias", "base_w1", "base_b1", "a1", "b1", "base_w3", "base_b3", "a3", "b3"]}
    before = {k: array_sha(v.numpy()) for k, v in fixed.items()}
    def replay(j=None, row=None):
        w1 = fixed["base_w1"].clone()
        if j is not None: w1[j] = tensor(row)
        mask = np.ones(768, dtype=bool)
        if j is not None: mask[j] = False
        preserved = bool(np.array_equal(w1.numpy()[mask].view(np.uint32), fixed["base_w1"].numpy()[mask].view(np.uint32)))
        values = {k: [] for k in ["h1", "z", "h3", "logits"]}
        with torch.no_grad():
            for m in data["marker_m"]:
                h1 = f.layer_norm(tensor(m[None]), (768,), fixed["base_ln_weight"], fixed["base_ln_bias"], 1e-5)
                z = f.linear(h1, w1, fixed["base_b1"]).index_add(-1, torch.arange(4), f.linear(f.linear(h1, fixed["a1"]), fixed["b1"]))
                h3 = f.gelu(z, approximate="none")
                logits = f.linear(h3, fixed["base_w3"][None], fixed["base_b3"]).index_add(
                    -1, torch.tensor([0]), f.linear(f.linear(h3, fixed["a3"]), fixed["b3"])).squeeze(-1)
                for k, value in [("h1", h1), ("z", z), ("h3", h3), ("logits", logits)]: values[k].append(value[0].numpy().copy())
        return {k: np.stack(v) for k, v in values.items()}, preserved
    baseline, _ = replay()
    baseline_checks = {}
    for k, key in [("h1", "h1"), ("z", "native_z"), ("h3", "captured_h3"), ("logits", "captured_logits")]:
        target = data[key].astype(np.float32)
        baseline_checks[k] = {"bitwise_equal": bool(np.array_equal(baseline[k].view(np.uint32), target.view(np.uint32))),
            "finite": bool(np.isfinite(baseline[k]).all()), "actual_sha256": array_sha(baseline[k]), "target_sha256": array_sha(target)}
    records, arrays = [], {"baseline_logits": baseline["logits"]}
    selected = dict(choose_rows(data["head"]))
    for r in fit["records"]:
        rec = {k: r[k] for k in ["id", "choice", "row_index", "profile"]}
        try:
            if r["row_index"] != selected[r["choice"]]: raise ValueError("fixed row choice changed")
            if r["status"] != "stored":
                rec.update(status="not_stored", construction_status=r["status"]); records.append(rec); continue
            stored = candidates[r["stored_row_npz_key"]]; row = candidates[r["reloaded_f32_npz_key"]]; j = r["row_index"]
            if stored.shape != (768,) or str(stored.dtype) != r["profile"] or row.dtype != np.float32 or row.shape != (768,):
                raise ValueError("stored row shape/dtype mismatch")
            if array_sha(stored) != r["stored_row_sha256"] or array_sha(row) != r["reloaded_f32_sha256"]:
                raise ValueError("stored profile identity changed")
            if not np.array_equal(stored.astype(np.float32).view(np.uint32), row.view(np.uint32)): raise ValueError("reload identity mismatch")
            if array_sha(data["base_w1"][j].astype(np.float32)) != r["original_f32_sha256"]: raise ValueError("original row identity mismatch")
            actual, preserved = replay(j, row); finite = all(np.isfinite(v).all() for v in actual.values())
            arrays[r["id"]+"__logits"], arrays[r["id"]+"__selected_z"] = actual["logits"], actual["z"][..., j]
            rec.update(status="replayed" if finite else "native_nonfinite", native_finite=finite,
                native_logits_sha256=array_sha(actual["logits"]), native_row_sha256=array_sha(row), other_base_rows_unchanged=preserved)
            if finite:
                rec.update(native_metrics=metrics(actual["logits"].astype(np.float64), data["targets"], data["target_slots"]),
                    native_preactivation_max_abs_residual=float(np.max(np.abs(actual["z"][..., j].astype(np.float64)-candidates[r["choice"]+"__zstar"]))),
                    max_abs_native_vs_stored_f64=float(np.max(np.abs(actual["logits"]-candidates[r["id"]+"__stored_f64_logits"]))),
                    **update_norms(data, j, row))
        except Exception as error: rec.update(status="native_failed", error=str(error))
        records.append(rec)
    constants_unchanged = all(array_sha(v.numpy()) == before[k] for k, v in fixed.items())
    identities(args, load=False)
    if sha(cp) != seal["candidate_archive_sha256"] or sha(rp) != seal["results_sha256"] or torch.cuda.is_initialized():
        raise ValueError("frozen output or CPU invariant changed")
    np.savez_compressed(private, **arrays); private.chmod(0o600)
    result = {"schema": "hepta.one_row.native.v1", "complete": len(records) == 4,
        "input_sha256": protocol["input_sha256"], "protocol_sha256": args.protocol_sha256,
        "source_manifest_sha256": args.source_manifest_sha256, "construction_seal_sha256": args.construction_seal_sha256,
        "baseline": baseline_checks, "baseline_all_bitwise_equal": all(x["bitwise_equal"] and x["finite"] for x in baseline_checks.values()),
        "records": records, "native_arrays_sha256": sha(private), "fixed_base_biases_and_lora_unchanged": constants_unchanged,
        "per_group_shape": [1, 7, 768], "groups_concatenated": False, "torch": str(torch.__version__),
        "dtype": "torch.float32", "encoder_forwards": 0, "production_writes": 0, "winner_selected": False,
        "input_and_sources_unchanged": True, "cost_includes_lazy_torch_import": True, "cost": cost(started)}
    save(output, result)
    print(json.dumps({"complete": result["complete"], "baseline_all_bitwise_equal": result["baseline_all_bitwise_equal"],
                      "result_sha256": sha(output), "native_arrays_sha256": sha(private), "cost": result["cost"]}))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["construct", "native"], required=True)
    for name in ["inputs", "input-manifest", "protocol", "source-manifest", "source-root", "out"]:
        p.add_argument("--"+name, type=Path, required=True)
    for name in ["protocol-sha256", "source-manifest-sha256"]: p.add_argument("--"+name, required=True)
    p.add_argument("--construction-seal", type=Path); p.add_argument("--construction-seal-sha256")
    args = p.parse_args(); started = time.perf_counter()
    if os.environ.get("OPENBLAS_NUM_THREADS") != "1" or os.environ.get("OMP_NUM_THREADS") != "1":
        raise ValueError("fixed single-thread environment required")
    protocol, _, data = identities(args)
    if protocol["schema"] != "hepta.laya_single_body_row.protocol.v1": raise ValueError("wrong protocol schema")
    if args.stage == "construct": build(args, protocol, data, started)
    else: native(args, protocol, data, started)
if __name__ == "__main__": main()
