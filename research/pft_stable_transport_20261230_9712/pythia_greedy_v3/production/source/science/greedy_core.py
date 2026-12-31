"""Known-feature construction and actual-token greedy loop; no model implementation."""
from fractions import Fraction
import math
import numpy as np
from greedy_io import array_record


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def logits_metrics(logits, target, edited_ids=None):
    scores = np.asarray(logits)
    if scores.dtype != np.float32 or scores.ndim != 1 or scores.size < 2 or not np.isfinite(scores).all():
        raise ValueError("invalid_native_f32_logits")
    if not 0 <= int(target) < scores.size:
        raise ValueError("target_outside_head")
    target = int(target)
    other = scores.copy()
    other[target] = -np.inf
    competitor = int(np.argmax(other))
    gap = Fraction(float(scores[target])) - Fraction(float(scores[competitor]))
    x = scores.astype(np.float64)
    shifted = x - x.max()
    logp = shifted[target] - np.log(np.exp(shifted).sum())
    result = {"argmax": int(np.argmax(scores)), "target": target,
              "competitor": competitor, "margin_exact": rational(gap),
              "margin_float64": float(gap), "margin_at_least_one": gap >= 1,
              "target_nll": float(-logp), "target_probability": float(np.exp(logp))}
    if edited_ids is not None:
        ids = np.asarray(edited_ids, dtype=np.int64)
        if target not in ids or len(ids) != len(set(ids.tolist())):
            raise ValueError("invalid_edited_token_set")
        mask = np.ones(scores.size, dtype=bool)
        mask[ids] = False
        maxima = [float(scores[mask].max())] if mask.any() else []
        maxima.extend(float(scores[i]) for i in ids if i != target)
        compressed = Fraction(float(scores[target])) - Fraction(max(maxima))
        result["compressed_margin_exactly_matches"] = compressed == gap
    return result


def protection_metrics(before, after):
    if before.dtype != np.float32 or after.dtype != np.float32 or before.shape != after.shape or before.ndim != 1:
        raise ValueError("protection_logits_shape_or_dtype")
    if not np.isfinite(before).all() or not np.isfinite(after).all():
        raise ValueError("nonfinite_protection_logits")
    changed = np.flatnonzero(before.view(np.uint32) != after.view(np.uint32))
    maximum = max((abs(Fraction(float(before[i])) - Fraction(float(after[i]))) for i in changed),
                  default=Fraction(0))
    a, b = before.astype(np.float64), after.astype(np.float64)
    la = a - a.max(); la -= np.log(np.exp(la).sum())
    lb = b - b.max(); lb -= np.log(np.exp(lb).sum())
    same_argmax = int(np.argmax(before)) == int(np.argmax(after))
    return {"changed_logit_bit_patterns": int(changed.size),
            "max_abs_difference_exact": rational(maximum),
            "max_abs_difference_float64": float(maximum),
            "max_difference_at_most_1_over_5000": maximum <= Fraction(1, 5000),
            "argmax_unchanged": same_argmax,
            "approximate_parent_to_candidate_kl": float(np.sum(np.exp(la) * (la - lb))),
            "passed": maximum <= Fraction(1, 5000) and same_argmax}


def greedy_decode(predict, prompt, target, eos):
    if not prompt or not target or target[-1] != eos or eos in target[:-1]:
        raise ValueError("invalid_decode_contract")
    prefix, generated, steps = list(prompt), [], []
    for step in range(len(target)):
        output = predict(prefix.copy(), step, int(target[step]))
        metrics = logits_metrics(output["logits"], target[step])
        token = metrics["argmax"]
        steps.append({"step": step, "call_id": output["call_id"], **metrics,
                      "input_length": len(prefix), "matched_target_prefix_before_step": generated == target[:step]})
        generated.append(token)
        prefix.append(token)
        if token == eos:
            break
    return {"generated_ids": generated, "target_ids": list(target), "steps": steps,
            "forward_calls": len(steps), "stopped_on_eos": generated[-1] == eos,
            "exact_sequence_including_eos": generated == target}


def exact_update_norm_squared(old_rows, new_rows):
    if old_rows.dtype != np.float32 or new_rows.dtype != np.float32 or old_rows.shape != new_rows.shape:
        raise ValueError("update_field_shape_or_dtype")
    if not np.isfinite(old_rows).all() or not np.isfinite(new_rows).all():
        raise ValueError("nonfinite_update_field")
    return sum(((Fraction(float(b)) - Fraction(float(a)))**2
                for a, b in zip(old_rows.flat, new_rows.flat)), Fraction(0))


def construct_patch(h, protected, head, targets, counts):
    if any(x.dtype != np.float32 or not np.isfinite(x).all() for x in (h, protected, head)):
        raise ValueError("construction_requires_finite_captured_f32")
    if h.ndim != 2 or protected.ndim != 2 or head.ndim != 2 or h.shape[1] != protected.shape[1] or h.shape[1] != head.shape[1]:
        raise ValueError("construction_shapes")
    targets = np.asarray(targets, dtype=np.int64)
    if targets.shape != (len(h),) or np.any(targets < 0) or np.any(targets >= len(head)):
        raise ValueError("construction_target_ids")
    hd, pd, w = h.astype(np.float64), protected.astype(np.float64), head.astype(np.float64)
    if min(pd.shape) == 0 or len(pd) >= pd.shape[1] or len(h) > pd.shape[1] - len(pd):
        raise ValueError("insufficient_protected_coordinate_dimension")
    counts["protection_svd_calls"] += 1
    _, ps, pvt = np.linalg.svd(pd, full_matrices=True)
    pc = np.finfo(np.float64).eps * max(pd.shape) * ps[0]
    if not np.isfinite(ps).all() or not np.all(ps > pc):
        raise ValueError("protected_full_row_rank_guard_failed")
    basis = pvt[len(pd):].T
    x = hd @ basis
    counts["target_svd_calls"] += 1
    u, s, vt = np.linalg.svd(x, full_matrices=False)
    cutoff = np.finfo(np.float64).eps * max(x.shape) * s[0]
    if not np.isfinite(s).all() or not np.all(s > cutoff):
        raise ValueError("target_protected_full_row_rank_guard_failed")
    counts["f64_full_vocab_reference_batches"] += 1
    scores = hd @ w.T
    own = scores[np.arange(len(h)), targets].copy()
    scores[np.arange(len(h)), targets] = -np.inf
    lift = np.maximum(0.0, 1.0002 + scores.max(axis=1) - own)
    ids = np.unique(targets)
    wanted = np.zeros((len(h), len(ids)), dtype=np.float64)
    wanted[np.arange(len(h)), np.searchsorted(ids, targets)] = lift
    delta = (basis @ (vt.T @ ((u.T @ wanted) / s[:, None]))).T
    absolute = w[ids] + delta
    if not np.isfinite(absolute).all():
        raise ValueError("nonfinite_f64_proposed_rows")
    with np.errstate(over="ignore", invalid="ignore"):
        rows = absolute.astype(np.float32)
    old = head[ids].copy()
    details = {"protection_singular_values": ps.tolist(), "target_singular_values": s.tolist(),
               "protection_rank_cutoff": float(pc), "target_rank_cutoff": float(cutoff),
               "target_condition_number": float(s[0] / s[-1]),
               "protection_basis_orthogonality": float(np.max(np.abs(basis.T @ basis - np.eye(basis.shape[1])))),
               "protection_basis_residual": float(np.max(np.abs(pd @ basis))),
               "specified_score_residual": float(np.max(np.abs(hd @ delta.T - wanted))),
               "ideal_protection_residual": float(np.max(np.abs(pd @ delta.T))),
               "edited_token_ids": ids.tolist(), "edited_rows": len(ids),
               "stored_finite": bool(np.isfinite(rows).all()),
               "fixed_score_minimum_scope_only": True, "radius_constraint": None}
    if details["stored_finite"]:
        norm2 = exact_update_norm_squared(old, rows)
        parent_norm = float(np.linalg.norm(w))
        details.update(stored_update_norm_squared_exact=rational(norm2),
                       stored_update_norm_approximate=math.sqrt(float(norm2)),
                       parent_head_norm_approximate=parent_norm,
                       relative_update_norm_approximate=math.sqrt(float(norm2)) / parent_norm if parent_norm else None)
    return {"row_ids": ids.astype(np.int64), "rows": rows, "original_rows": old}, details


def verify_patch(archive, manifest, original_head):
    expected = {"row_ids", "rows", "original_rows"}
    if set(archive) != expected or set(manifest["arrays"]) != expected:
        raise ValueError("patch_array_coverage")
    for key in expected:
        if array_record(archive[key]) != manifest["arrays"][key]:
            raise ValueError("patch_array_identity")
    ids, rows, old = (archive[k] for k in ("row_ids", "rows", "original_rows"))
    if ids.dtype != np.int64 or ids.ndim != 1 or not len(ids) or np.any(ids < 0) or np.any(ids >= len(original_head)):
        raise ValueError("patch_row_ids")
    if not np.array_equal(ids, np.unique(ids)) or rows.dtype != np.float32 or old.dtype != np.float32:
        raise ValueError("patch_dtype_or_order")
    if rows.shape != old.shape or rows.shape != (len(ids), original_head.shape[1]) or not np.isfinite(rows).all():
        raise ValueError("patch_shape_or_finiteness")
    if not np.array_equal(old.view(np.uint32), original_head[ids].view(np.uint32)):
        raise ValueError("patch_prior_rows_mismatch")
    final = original_head.copy()
    final[ids] = rows
    return final
