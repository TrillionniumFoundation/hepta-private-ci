#!/usr/bin/env python3
"""Frozen P15 saved-design diagnostic. Importing this file performs no science.

No native model, target generation, architecture installation or fresh validation.
The executable entry point is deliberately called only by the one-shot launcher.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import sys
import time
import traceback

import numpy as np


EXPERIMENT_ID = "hepta-p15-saved-collocation-d01ae8c518bc-recovery-v2"
HERE = Path(__file__).resolve().parent
THEORY = Path("/workspace/scratch/d01ae8c518bc/p15-saved-collocation-recovery-v2/original-theory-v1")
OUTPUT = HERE / "execution-v2"
N = 2560
OLD = 8
NEW = 15
TOTAL = 23
CELLS = (4, 5, 6, 7)
GAIN_FLOOR = float(1e-8)
PAIRS = tuple((i, j) for i in range(5) for j in range(i, 5))
MAX_OUTPUT_BYTES = 32 * 1024 * 1024
THREAD_KEYS = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_binary64": value.hex()}
    return value


def write_json(path: Path, value) -> None:
    data = (json.dumps(json_safe(value), ensure_ascii=False, indent=2,
                       allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(data)


def fraction_record(value: Fraction) -> dict:
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "binary64_display": float(value)}


def saved_fraction(record: dict) -> Fraction:
    return Fraction(int(record["numerator"]), int(record["denominator"]))


def save_arrays(path: Path, arrays: dict) -> dict:
    info = {}
    for name, a in arrays.items():
        a = np.asarray(a)
        if a.dtype.hasobject:
            raise ValueError("object arrays are not allowed")
        arrays[name] = a
        info[name] = {"shape": list(a.shape), "dtype": a.dtype.str,
                      "raw_bytes": a.nbytes,
                      "raw_c_order_sha256": sha(a.tobytes(order="C"))}
    with path.open("xb") as handle:
        np.savez(handle, **arrays)
    return info


class Book:
    """Semantic arithmetic counts, not measured hardware instruction/FLOP counts."""

    def __init__(self):
        self.attempted = defaultdict(int)
        self.completed = defaultdict(int)
        self.operations = []
        self.checks = []
        self.errors = []
        self.wall_start = time.perf_counter()
        self.cpu_start = time.process_time()

    def add(self, key, count=1):
        self.attempted[key] += int(count)
        self.completed[key] += int(count)

    def check(self, name, passed, **details):
        self.checks.append({"name": name, "passed": bool(passed),
                            "details": json_safe(details)})
        return bool(passed)

    def error(self, phase, error, **where):
        self.errors.append({"phase": phase, **where, "type": type(error).__name__,
                            "message": str(error), "traceback": traceback.format_exc()})

    def operation(self, name, fn, units=1, **metadata):
        self.attempted[name] += int(units)
        started = time.perf_counter()
        event = {"name": name, "units": int(units), **metadata}
        try:
            value = fn()
        except Exception as error:
            event.update(status="failed", exception_type=type(error).__name__,
                         message=str(error), wall_seconds=time.perf_counter()-started)
            self.operations.append(event)
            raise
        self.completed[name] += int(units)
        event.update(status="completed", wall_seconds=time.perf_counter()-started)
        self.operations.append(event)
        return value

    def progress(self, phase, **where):
        event = {"phase": phase, **where, "wall_seconds": time.perf_counter()-self.wall_start,
                 "cpu_seconds": time.process_time()-self.cpu_start,
                 "attempted": dict(self.attempted), "completed": dict(self.completed),
                 "errors_so_far": len(self.errors)}
        with (OUTPUT / "PROGRESS.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(json_safe(event), allow_nan=False) + "\n")
            handle.flush()
        print(json.dumps({"phase": phase, **where, "errors_so_far": len(self.errors)}),
              flush=True)


def finite(a, description):
    if not np.all(np.isfinite(a)):
        raise FloatingPointError(description + " contains a non-finite number")


def mm(a, b, key, book):
    a = np.asarray(a)
    b = np.asarray(b)
    if a.ndim != 2 or b.ndim not in (1, 2) or a.shape[1] != b.shape[0]:
        raise ValueError("matrix shape mismatch")
    terms = a.shape[0] * a.shape[1] * (b.shape[1] if b.ndim == 2 else 1)
    return book.operation(key, lambda: a @ b, units=terms,
                          left_shape=list(a.shape), right_shape=list(b.shape),
                          count_unit="scalar_product_terms")


def ordered_dot(a, b, key, book):
    """Separate binary64 products/adds, original row order, no FMA or reordering."""
    if len(a) != len(b):
        raise ValueError("ordered dot shape mismatch")
    book.attempted[key] += len(a)
    value = 0.0
    for left, right in zip(a, b):
        value = value + float(left) * float(right)
    book.completed[key] += len(a)
    book.add(key + ".accumulations", len(a))
    return value


def triangular_sweep(matrix, rhs, lower, key, book):
    """One actual substitution sweep; multiple RHS reuse the same factor."""
    rhs = np.asarray(rhs, dtype=np.float64)
    original_vector = rhs.ndim == 1
    b = rhs[:, None] if original_vector else rhs
    n, columns = b.shape
    if matrix.shape != (n, n):
        raise ValueError("triangular solve shape mismatch")
    result = np.zeros_like(b)
    book.attempted[key + ".sweeps"] += columns
    sequence = range(n) if lower else range(n - 1, -1, -1)
    for i in sequence:
        prior = range(i) if lower else range(i + 1, n)
        if not math.isfinite(float(matrix[i, i])) or matrix[i, i] == 0:
            raise FloatingPointError("invalid triangular diagonal")
        for column in range(columns):
            value = float(b[i, column])
            for j in prior:
                value = value - float(matrix[i, j]) * float(result[j, column])
                book.add(key + ".product_subtract_terms")
            result[i, column] = value / float(matrix[i, i])
            book.add(key + ".divisions")
    book.completed[key + ".sweeps"] += columns
    finite(result, key)
    return result[:, 0] if original_vector else result


def chol_solve(factor, rhs, book):
    rhs = np.asarray(rhs)
    columns = 1 if rhs.ndim == 1 else rhs.shape[1]
    book.attempted["cholesky_rhs"] += columns
    first = triangular_sweep(factor, rhs, True, "cholesky", book)
    result = triangular_sweep(factor.T, first, False, "cholesky", book)
    book.completed["cholesky_rhs"] += columns
    return result


def alias_groups(x, y, cell, directory, book):
    keys = [row.tobytes(order="C") for row in np.asarray(x, dtype="<f8")]
    if any(len(k) != 64 for k in keys):
        raise ValueError("wrong observable byte width")
    book.add("alias.key_count", N)
    book.add("alias.key_bytes", 64*N)
    book.add("alias.binary64_words_read", 8*N)
    order = list(range(N))
    width = 1
    layers = 0
    while width < N:
        merged = []
        for start in range(0, N, 2*width):
            left = order[start:start+width]
            right = order[start+width:start+2*width]
            i = j = 0
            while i < len(left) and j < len(right):
                book.add("alias.sort_full_key_comparisons")
                if keys[left[i]] <= keys[right[j]]:
                    merged.append(left[i]); i += 1
                else:
                    merged.append(right[j]); j += 1
            merged.extend(left[i:]); merged.extend(right[j:])
        order = merged
        layers += 1
        width *= 2
    book.add("alias.merge_layers", layers)
    by_first = [None] * N
    start = 0
    for end in range(1, N+1):
        same = False
        if end < N:
            book.add("alias.group_equality_comparisons")
            same = keys[order[start]] == keys[order[end]]
        if not same:
            members = order[start:end]
            by_first[members[0]] = members
            start = end
    y_fraction = [Fraction.from_float(float(v)) for v in y]
    book.add("alias.target_float_to_exact", N)
    records = []
    assignment = np.empty(N, dtype="<i4")
    seen = bytearray(N)
    total = Fraction(0)
    for members in by_first:
        if members is None:
            continue
        total_y = Fraction(0)
        total_y2 = Fraction(0)
        for index in members:
            if seen[index]:
                raise AssertionError("duplicate grouping member")
            seen[index] = 1
            yf = y_fraction[index]
            total_y += yf
            total_y2 += yf*yf
            book.add("alias.target_accumulations")
            book.add("alias.target_squares")
            book.add("alias.target_square_accumulations")
        mean = total_y / len(members)
        bound = total_y2 - total_y*mean
        book.add("alias.group_mean_divisions")
        book.add("alias.group_sum_times_mean")
        book.add("alias.group_bound_subtractions")
        if bound < 0:
            raise AssertionError("negative exact within-group bound")
        group_id = len(records)
        assignment[members] = group_id
        records.append({
            "group_id": group_id, "key_hex": keys[members[0]].hex(),
            "member_rows": members, "count": len(members),
            "sum_y": fraction_record(total_y), "sum_y2": fraction_record(total_y2),
            "mean_y": fraction_record(mean), "within_group_sse": fraction_record(bound),
            "target_conflict": bound > 0,
        })
        total += bound
        book.add("alias.group_bound_accumulations")
    book.check(f"cell{cell}.all_rows_grouped_once", all(seen), rows=N)
    book.check(f"cell{cell}.merge_layers", layers == 12, actual=layers)
    mse_bound = total / N
    book.add("alias.cell_mse_divisions")
    output = {
        "cell_id": cell, "key_definition": "64 original little-endian binary64 bytes",
        "signed_zero_policy": "separate; conservative refinement of real-valued equality",
        "deterministic_observation_scope": "same eight input bytes and fixed model state",
        "group_count": len(records), "groups": records,
        "alias_sse_lower": fraction_record(total),
        "alias_mse_lower": fraction_record(mse_bound),
        "positive_exact_alias_lower": total > 0,
    }
    write_json(directory / "ALIAS_GROUPS.json", output)
    return total, y_fraction, assignment, np.asarray(order, dtype="<i4"), output


def features(x, book):
    clipped = np.empty((N, 5), dtype=np.float64)
    flags = np.zeros((N, 5), dtype=np.int8)
    for row in range(N):
        for j in range(5):
            value = float(x[row, j+1])
            flags[row, j] = -1 if value < -1.0 else (1 if value > 1.0 else 0)
            clipped[row, j] = min(1.0, max(-1.0, value))
            book.add("feature.clip_inputs")
    z = np.empty((N, NEW), dtype=np.float64)
    for column, (i, j) in enumerate(PAIRS):
        for row in range(N):
            z[row, column] = float(clipped[row, i]) * float(clipped[row, j])
            book.add("feature.products")
    finite(z, "P15")
    return z, {
        "X": x, "input_words_u64": x.view("<u8"),
        "clipped_boundaries": clipped, "clip_flags": flags, "Z": z,
        "pair_order": np.asarray(PAIRS, dtype=np.int8),
    }


def projection_candidate(x, z, y, book, arrays):
    q, r = book.operation("qr_x", lambda: np.linalg.qr(x, mode="reduced"),
                          shape=list(x.shape), mode="reduced", pivoting=False)
    arrays.update(Q=q, R=r)
    finite(q, "Q"); finite(r, "R")
    threshold = 64*np.finfo(np.float64).eps*max(N, OLD)*float(np.max(np.abs(r)))
    full_rank = bool(np.all(np.abs(np.diag(r)) > threshold))
    if not full_rank:
        raise ArithmeticError("frozen nonpivot QR full-rank condition failed")
    qty = mm(q.T, y, "projection.qt_y_terms", book)
    residual = y - mm(q, qty, "projection.q_qty_terms", book)
    qtz = mm(q.T, z, "projection.qt_z_terms", book)
    perpendicular = z - mm(q, qtz, "projection.q_qtz_terms", book)
    book.add("projection.residual_subtractions", N)
    book.add("projection.z_perp_subtractions", N*NEW)
    arrays.update(Qt_y=qty, Qt_Z=qtz, old_projection_residual=residual,
                  Z_perp=perpendicular)
    u, sigma, vt = book.operation("svd_z_perp",
                                  lambda: np.linalg.svd(perpendicular, full_matrices=False),
                                  shape=list(perpendicular.shape), full_matrices=False)
    finite(u, "U"); finite(sigma, "singular values"); finite(vt, "Vt")
    sv_threshold = 64*np.finfo(np.float64).eps*max(N, NEW)*float(sigma[0])
    keep = sigma > sv_threshold if sigma[0] != 0 else np.zeros(NEW, dtype=bool)
    rank = int(np.count_nonzero(keep))
    alpha = mm(u[:, keep].T, residual, "projection.svd_ut_r_terms", book)
    quotient = alpha / sigma[keep]
    book.add("projection.singular_value_divisions", rank)
    gamma = mm(vt[keep].T, quotient, "projection.svd_v_gamma_terms", book)
    book.add("svd_pseudoinverse_rhs")
    y_adjusted = y - mm(z, gamma, "projection.z_gamma_terms", book)
    book.add("projection.adjusted_y_subtractions", N)
    old_rhs = mm(q.T, y_adjusted, "projection.qt_adjusted_y_terms", book)
    theta = triangular_sweep(r, old_rhs, False, "projection_r", book)
    coefficients = np.concatenate((theta, gamma))
    innovation = mm(u[:, keep], alpha, "projection.innovation_terms", book)
    prediction = mm(np.column_stack((x, z)), coefficients,
                    "projection.final_prediction_terms", book)
    new_residual = y - prediction
    book.add("projection.final_residual_subtractions", N)
    old_sse = ordered_dot(residual, residual, "projection.old_sse_terms", book)
    new_sse = ordered_dot(new_residual, new_residual, "projection.new_sse_terms", book)
    innovation_square = ordered_dot(innovation, innovation,
                                    "projection.innovation_square_terms", book)
    arrays.update(U=u, singular_values=sigma, Vt=vt, rank_mask=keep,
                  svd_rhs_alpha=alpha, svd_divided_alpha=quotient,
                  coefficients=coefficients, innovation=innovation,
                  prediction=prediction, residual=new_residual)
    return coefficients, {
        "success": True, "qr_rank_threshold": threshold,
        "svd_rank_threshold": sv_threshold, "rank": rank,
        "old_projection_sse_float": old_sse, "augmented_sse_float": new_sse,
        "innovation_squared_float": innovation_square,
        "projection_identity_defect_float": (old_sse-new_sse)-innovation_square,
        "identity_scope": "binary64 diagnostic; no rigorous tolerance-based certificate",
        "gain_feasible_float": bool(theta[6] >= GAIN_FLOOR and theta[7] >= GAIN_FLOOR),
    }


def data_moments(design, y, book):
    gram = np.empty((TOTAL, TOTAL), dtype=np.float64)
    for i in range(TOTAL):
        for j in range(i, TOTAL):
            kind = ("moments.old_gram_terms" if j < OLD else
                    "moments.cross_gram_terms" if i < OLD else "moments.new_gram_terms")
            value = ordered_dot(design[:, i], design[:, j], kind, book) / N
            book.add("moments.mean_divisions")
            gram[i, j] = gram[j, i] = value
    rhs = np.empty(TOTAL, dtype=np.float64)
    for j in range(TOTAL):
        rhs[j] = ordered_dot(design[:, j], y, "moments.rhs_terms", book) / N
        book.add("moments.mean_divisions")
    square = ordered_dot(y, y, "moments.target_square_terms", book) / N
    book.add("moments.mean_divisions")
    finite(gram, "data Gram"); finite(rhs, "data RHS")
    return gram, rhs, square


def evaluate_face(coefficients, design, y, q, target, anchor, scales,
                  active, model, mask, cell, book):
    finite(coefficients, "face coefficients")
    gradient = mm(q, coefficients, "ridge.kkt_matvec_terms", book) - target
    book.add("ridge.kkt_rhs_subtractions", len(coefficients))
    finite(gradient, "face KKT gradient")
    free = [i for i in range(len(coefficients)) if i not in active]
    tolerance = float(1e-8) * (1 + float(np.max(np.abs(target))))
    stationarity = max((abs(float(gradient[i])) for i in free), default=0.0)
    active_min = min((float(gradient[i]) for i in active), default=None)
    primal = bool(coefficients[6] >= GAIN_FLOOR and coefficients[7] >= GAIN_FLOOR)
    prediction = mm(design, coefficients, "ridge.face_prediction_terms", book)
    residual = y-prediction
    book.add("ridge.face_residual_subtractions", N)
    finite(prediction, "face prediction"); finite(residual, "face residual")
    mse = ordered_dot(residual, residual, "ridge.face_sse_terms", book) / N
    book.add("ridge.face_mse_divisions")
    prior_error = scales*(coefficients[:OLD]-anchor)
    book.add("ridge.prior_subtractions", OLD)
    book.add("ridge.prior_scale_products", OLD)
    old_penalty = ordered_dot(prior_error, prior_error, "ridge.prior_square_terms", book)
    gamma = coefficients[OLD:]
    new_penalty = ordered_dot(gamma, gamma, "ridge.new_penalty_terms", book)
    objective = mse + old_penalty + new_penalty
    book.add("ridge.objective_additions", 2)
    kkt = (primal and math.isfinite(objective) and stationarity <= tolerance and
           (active_min is None or active_min >= -tolerance))
    record = {
        "cell_id": cell, "model": model, "mask": mask, "success": True,
        "active_old_coordinates": active, "coefficients": coefficients.tolist(),
        "primal_valid": primal, "kkt_valid": bool(kkt),
        "kkt_half_gradient": gradient.tolist(),
        "free_stationarity_max": stationarity, "active_gradient_min": active_min,
        "full_normal_equation_rhs": target.tolist(), "kkt_tolerance": tolerance,
        "mse_float": mse, "old_penalty_float": old_penalty,
        "new_penalty_float": new_penalty, "objective_float": objective,
    }
    return record, prediction, residual


def ridge_candidates(design, y, gram, rhs, anchor, scales, cell, book, arrays):
    q = gram.copy()
    target = rhs.copy()
    scales_squared = scales*scales
    book.add("ridge.fixed_scale_squares", OLD)
    for i in range(OLD):
        q[i, i] += scales_squared[i]
        target[i] += scales_squared[i]*anchor[i]
        book.add("ridge.old_prior_diagonal_additions")
        book.add("ridge.old_prior_rhs_products")
        book.add("ridge.old_prior_rhs_additions")
    for i in range(OLD, TOTAL):
        q[i, i] += 1.0
        book.add("ridge.new_prior_diagonal_additions")
    arrays.update(data_gram=gram, data_rhs=rhs, Q_full=q, target_full=target,
                  fixed_anchor=anchor, fixed_old_scales=scales,
                  base_coefficients=np.full((4, OLD), np.nan),
                  augmented_coefficients=np.full((4, TOTAL), np.nan),
                  base_prediction=np.full((4, N), np.nan),
                  base_residual=np.full((4, N), np.nan),
                  augmented_prediction=np.full((4, N), np.nan),
                  augmented_residual=np.full((4, N), np.nan),
                  base_success=np.zeros(4, dtype=bool),
                  augmented_success=np.zeros(4, dtype=bool))
    all_records = []
    for mask in range(4):
        active = [i for i in (6, 7) if mask & (1 << (i-6))]
        free = [i for i in range(OLD) if i not in active]
        prescribed = np.full(len(active), GAIN_FLOOR)
        base_record = {"cell_id": cell, "model": "base", "mask": mask,
                       "success": False, "kkt_valid": False}
        augmented_record = {"cell_id": cell, "model": "augmented", "mask": mask,
                            "success": False, "kkt_valid": False}
        prefix = "mask_" + str(mask) + "_"
        arrays[prefix+"active"] = np.asarray(active, dtype=np.int8)
        arrays[prefix+"free"] = np.asarray(free, dtype=np.int8)
        try:
            h = q[np.ix_(free, free)]
            k = q[np.ix_(free, range(OLD, TOTAL))]
            reduced_b = target[free] - mm(q[np.ix_(free, active)], prescribed,
                                         "ridge.old_active_rhs_terms", book)
            reduced_d = target[OLD:] - mm(q[np.ix_(range(OLD, TOTAL), active)],
                                         prescribed, "ridge.new_active_rhs_terms", book)
            book.add("ridge.active_rhs_subtractions", len(free)+NEW)
            arrays.update({prefix+"H_free": h, prefix+"K_free": k,
                           prefix+"reduced_b": reduced_b, prefix+"reduced_d": reduced_d})
            lh = book.operation("cholesky_old", lambda: np.linalg.cholesky(h),
                                cell=cell, mask=mask, shape=list(h.shape))
            finite(lh, "old Cholesky")
            arrays[prefix+"L_old"] = lh
            solved = chol_solve(lh, np.column_stack((reduced_b, k)), book)
            arrays[prefix+"solved_old_rhs_and_K"] = solved
            theta_base = np.empty(OLD)
            theta_base[active] = GAIN_FLOOR
            theta_base[free] = solved[:, 0]
            try:
                base_record, prediction, residual = evaluate_face(
                    theta_base, design[:, :OLD], y, q[:OLD, :OLD], target[:OLD],
                    anchor, scales, active, "base", mask, cell, book)
                arrays["base_coefficients"][mask] = theta_base
                arrays["base_prediction"][mask] = prediction
                arrays["base_residual"][mask] = residual
                arrays["base_success"][mask] = True
            except Exception as error:
                book.error("ridge_base_face", error, cell=cell, mask=mask)
                base_record["failure"] = str(error)
            # Keep the full unaveraged binary64 Schur matrix. Cholesky uses its
            # documented lower triangle. Asymmetry is reported, never repaired.
            schur = q[OLD:, OLD:] - mm(k.T, solved[:, 1:],
                                       "ridge.schur_matrix_terms", book)
            reduced_r = reduced_d - mm(k.T, solved[:, 0],
                                      "ridge.schur_rhs_terms", book)
            book.add("ridge.schur_subtractions", NEW*NEW+NEW)
            arrays[prefix+"Schur"] = schur
            arrays[prefix+"Schur_rhs"] = reduced_r
            asymmetry = float(np.max(np.abs(schur-schur.T)))
            book.add("ridge.schur_asymmetry_subtractions", NEW*NEW)
            finite(schur, "Schur matrix")
            ls = book.operation("cholesky_schur", lambda: np.linalg.cholesky(schur),
                                cell=cell, mask=mask, shape=list(schur.shape))
            finite(ls, "Schur Cholesky")
            arrays[prefix+"L_schur"] = ls
            gamma = chol_solve(ls, reduced_r, book)
            theta = theta_base.copy()
            theta[free] = solved[:, 0] - mm(solved[:, 1:], gamma,
                                           "ridge.old_backsubstitution_terms", book)
            book.add("ridge.old_backsubstitution_subtractions", len(free))
            coefficients = np.concatenate((theta, gamma))
            augmented_record, prediction, residual = evaluate_face(
                coefficients, design, y, q, target, anchor, scales, active,
                "augmented", mask, cell, book)
            augmented_record.update(
                schur_asymmetry_max_float=asymmetry,
                schur_factor_uses="numpy.linalg.cholesky lower triangle; no averaging",
                old_factor_min_diagonal=float(np.min(np.diag(lh))),
                schur_factor_min_diagonal=float(np.min(np.diag(ls))),
                schur_gain_float=ordered_dot(reduced_r, gamma, "ridge.schur_gain_terms", book))
            if base_record["success"]:
                augmented_record["same_face_objective_improvement_float"] = (
                    base_record["objective_float"]-augmented_record["objective_float"])
            arrays["augmented_coefficients"][mask] = coefficients
            arrays["augmented_prediction"][mask] = prediction
            arrays["augmented_residual"][mask] = residual
            arrays["augmented_success"][mask] = True
        except Exception as error:
            book.error("ridge_face", error, cell=cell, mask=mask)
            if not base_record["success"]:
                base_record["failure"] = str(error)
            augmented_record["failure"] = str(error)
        all_records.extend((base_record, augmented_record))
        book.add("active_set_records", 2)
        book.progress("ridge_mask_completed", cell=cell, mask=mask)
    selected = {}
    for model in ("base", "augmented"):
        valid = [r for r in all_records if r["model"] == model and r["kkt_valid"]]
        choice = min(valid, key=lambda r: (r["objective_float"], r["mask"])) if valid else None
        selected[model] = choice
        book.check(f"cell{cell}.{model}.has_kkt_valid_candidate", choice is not None,
                   candidate_count=4, valid_count=len(valid))
    return all_records, selected


def exact_objectives(design, y_fraction, anchor, scales, vectors,
                     alias_lower, old_lower, cell, book):
    """Audit produced binary64 vectors exactly; no exact fitting/linear solve."""
    rows = [[Fraction.from_float(float(value)) for value in row] for row in design]
    book.add("exact.design_binary64_to_fraction", N*TOTAL)
    af = [Fraction.from_float(float(v)) for v in anchor]
    sf = [Fraction.from_float(float(v)) for v in scales]
    floor = Fraction.from_float(GAIN_FLOOR)
    book.add("exact.anchor_scale_floor_conversions", 2*OLD+1)
    records = []
    for name, coefficient in vectors:
        if coefficient is None:
            records.append({"name": name, "success": False,
                            "reason": "the frozen numerical phase produced no candidate"})
            continue
        finite(coefficient, "exact-audit coefficient input")
        cf = [Fraction.from_float(float(v)) for v in coefficient]
        book.add("exact.coefficient_binary64_to_fraction", len(cf))
        sse = Fraction(0)
        residual_stream = hashlib.sha256()
        for row, yf in zip(rows, y_fraction):
            prediction = Fraction(0)
            for j in range(len(cf)):
                prediction += row[j]*cf[j]
                book.add("exact.residual_product_terms")
                book.add("exact.prediction_accumulations")
            residual = yf-prediction
            sse += residual*residual
            book.add("exact.residual_subtractions")
            book.add("exact.residual_square_terms")
            book.add("exact.sse_accumulations")
            # A reproducible audit stream, not a replacement for the retained
            # full design/coefficient operands or binary64 prediction arrays.
            residual_stream.update((str(residual.numerator)+"/"+
                                    str(residual.denominator)+"\n").encode("ascii"))
        old_penalty = Fraction(0)
        for j in range(OLD):
            weighted = sf[j]*(cf[j]-af[j])
            old_penalty += weighted*weighted
            book.add("exact.prior_subtractions")
            book.add("exact.prior_scale_products")
            book.add("exact.prior_squares")
            book.add("exact.prior_accumulations")
        new_penalty = Fraction(0)
        gamma_l1 = Fraction(0)
        for value in cf[OLD:]:
            new_penalty += value*value
            gamma_l1 += abs(value)
            book.add("exact.new_penalty_squares")
            book.add("exact.new_penalty_accumulations")
            book.add("exact.new_l1_accumulations")
        mse = sse / N
        objective = mse + old_penalty + new_penalty
        book.add("exact.mse_divisions")
        book.add("exact.objective_additions", 2)
        gain_feasible = cf[6] >= floor and cf[7] >= floor
        book.check(f"cell{cell}.{name}.sse_ge_alias_exact", sse >= alias_lower)
        if len(cf) == OLD:
            book.check(f"cell{cell}.{name}.sse_ge_old_witness_exact", sse >= old_lower)
        records.append({
            "name": name, "success": True, "coefficient_count": len(cf),
            "coefficients_exact": [fraction_record(v) for v in cf],
            "sse": fraction_record(sse), "mse": fraction_record(mse),
            "old_penalty": fraction_record(old_penalty),
            "new_penalty": fraction_record(new_penalty),
            "objective": fraction_record(objective),
            "gamma_l1": fraction_record(gamma_l1),
            "gain_floor_exact": fraction_record(floor),
            "gain_feasible_exact": gain_feasible,
            "strictly_below_old_unconstrained_sse_lower": sse < old_lower,
            "gain_feasible_and_strictly_below_old_sse_lower": gain_feasible and sse < old_lower,
            "exact_residual_stream_sha256": residual_stream.hexdigest(),
            "scope": "saved dyadic operands only; no model forward/installation/fresh validation",
        })
    successful = {r["name"]: r for r in records if r["success"]}
    comparison = {}
    if "selected_base_ridge" in successful and "selected_augmented_ridge" in successful:
        old_j = saved_fraction(successful["selected_base_ridge"]["objective"])
        new_j = saved_fraction(successful["selected_augmented_ridge"]["objective"])
        difference = old_j-new_j
        book.add("exact.selected_objective_subtractions")
        comparison = {"old_minus_new_objective": fraction_record(difference),
                      "new_objective_strictly_smaller_exact": difference > 0}
    return {"cell_id": cell, "old_sse_lower": fraction_record(old_lower),
            "alias_sse_lower": fraction_record(alias_lower),
            "records": records, "selected_ridge_comparison": comparison}


EXPECTED_COUNTS = {
    "alias.key_count": 10240,
    "alias.key_bytes": 655360,
    "alias.binary64_words_read": 81920,
    "alias.merge_layers": 48,
    "alias.target_squares": 10240,
    "alias.target_accumulations": 10240,
    "feature.clip_inputs": 51200,
    "feature.products": 153600,
    "moments.old_gram_terms": 368640,
    "moments.cross_gram_terms": 1228800,
    "moments.new_gram_terms": 1228800,
    "moments.rhs_terms": 235520,
    "moments.target_square_terms": 10240,
    "projection.qt_y_terms": 81920,
    "projection.q_qty_terms": 81920,
    "projection.qt_z_terms": 1228800,
    "projection.q_qtz_terms": 1228800,
    "qr_x": 4,
    "svd_z_perp": 4,
    "svd_pseudoinverse_rhs": 4,
    "projection_r.sweeps": 4,
    "cholesky_old": 16,
    "cholesky_schur": 16,
    "cholesky_rhs": 272,
    "cholesky.sweeps": 544,
    "cholesky.product_subtract_terms": 14240,
    "cholesky.divisions": 4064,
    "projection_r.product_subtract_terms": 112,
    "projection_r.divisions": 32,
    "ridge.schur_matrix_terms": 25200,
    "ridge.schur_rhs_terms": 1680,
    "ridge.old_backsubstitution_terms": 1680,
    "ridge.old_active_rhs_terms": 104,
    "ridge.new_active_rhs_terms": 240,
    "ridge.kkt_matvec_terms": 9488,
    "ridge.face_prediction_terms": 1269760,
    "ridge.face_sse_terms": 81920,
    "moments.mean_divisions": 1200,
    "active_set_records": 32,
    "exact.residual_product_terms": 634880,
    "exact.residual_square_terms": 40960,
}


def verify_freeze():
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    verified = []
    for entry in freeze["files"]:
        path = HERE / entry["path"]
        if not path.is_file() or path.is_symlink():
            raise ValueError("invalid frozen implementation file: " + str(path))
        data = path.read_bytes()
        if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
            raise ValueError("implementation freeze mismatch: " + str(path))
        verified.append({"path": str(path), "bytes": len(data), "sha256": sha(data)})
    for entry in freeze["external_inputs"]:
        path = Path(entry["path"])
        if not path.is_file() or path.is_symlink():
            raise ValueError("invalid frozen external input: " + str(path))
        data = path.read_bytes()
        if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
            raise ValueError("external input freeze mismatch: " + str(path))
        verified.append({"path": str(path), "bytes": len(data), "sha256": sha(data)})
    return verified


def environment_check():
    env = json.loads((HERE / "ENVIRONMENT_SNAPSHOT.json").read_text())
    observed = {
        "python_version": platform.python_version(), "numpy_version": np.__version__,
        "machine": platform.machine(), "byteorder": sys.byteorder,
        "python_executable_realpath": str(Path(sys.executable).resolve()),
    }
    for name, value in observed.items():
        if value != env[name]:
            raise RuntimeError("frozen environment mismatch: " + name)
    for name in THREAD_KEYS:
        if os.environ.get(name) != "1":
            raise RuntimeError("non-pinned BLAS thread environment: " + name)
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise RuntimeError("PYTHONHASHSEED must be 0")
    observed["thread_environment"] = {name: os.environ[name] for name in THREAD_KEYS}
    observed["pythonhashseed"] = os.environ["PYTHONHASHSEED"]
    return observed


def run_cell(cell, index, original, saved_regression, old_result, book, array_index):
    directory = OUTPUT / f"cell_{cell}"
    directory.mkdir()
    x = np.array(original[:, :, index, :OLD].reshape(N, OLD), dtype="<f8", order="C")
    y = np.array(original[:, :, index, OLD].reshape(N), dtype="<f8")
    finite(x, "original X"); finite(y, "original y")
    anchor = np.asarray(saved_regression["current_anchor"], dtype=np.float64)
    scales = np.asarray(saved_regression["column_scales"], dtype=np.float64)
    if anchor.shape != (OLD,) or scales.shape != (OLD,) or not np.all(scales > 0):
        raise ValueError("invalid frozen anchor/scales")
    finite(anchor, "anchor"); finite(scales, "scales")
    if (saved_regression["rows"] != N or saved_regression["lambda_drive"] != 1 or
            float(saved_regression["gain_minimum"]).hex() != GAIN_FLOOR.hex()):
        raise ValueError("original regression profile mismatch")
    if old_result["cell_id"] != cell or old_result["shape"] != [N, OLD]:
        raise ValueError("original witness ordering mismatch")
    alias, yf, assignment, order, alias_output = alias_groups(
        x, y, cell, directory, book)
    book.progress("alias_complete", cell=cell)
    z, feature_arrays = features(x, book)
    feature_arrays.update(y=y, alias_group_id=assignment,
                          alias_key_sorted_row_order=order)
    book.check(f"cell{cell}.p15_range", bool(np.all(np.abs(z) <= 1)))
    array_index[f"cell_{cell}/FEATURES.npz"] = save_arrays(
        directory / "FEATURES.npz", feature_arrays)
    book.progress("feature_complete", cell=cell)
    projection_arrays = {}
    projection_coefficients = None
    try:
        projection_coefficients, projection_record = projection_candidate(
            x, z, y, book, projection_arrays)
        finite(projection_coefficients, "projection coefficients")
    except Exception as error:
        book.error("projection", error, cell=cell)
        projection_record = {"success": False, "failure": str(error)}
    array_index[f"cell_{cell}/PROJECTION.npz"] = save_arrays(
        directory / "PROJECTION.npz", projection_arrays)
    write_json(directory / "PROJECTION.json", projection_record)
    book.progress("projection_complete", cell=cell)
    design = np.column_stack((x, z))
    gram, rhs, mean_y2 = data_moments(design, y, book)
    ridge_arrays = {"target_mean_square": np.asarray(mean_y2)}
    records, selected = ridge_candidates(
        design, y, gram, rhs, anchor, scales, cell, book, ridge_arrays)
    anchor_prediction = mm(x, anchor, "anchor.prediction_terms", book)
    ridge_arrays["anchor_prediction"] = anchor_prediction
    ridge_arrays["anchor_residual"] = y-anchor_prediction
    book.add("anchor.residual_subtractions", N)
    array_index[f"cell_{cell}/RIDGE.npz"] = save_arrays(
        directory / "RIDGE.npz", ridge_arrays)
    selection = {
        "cell_id": cell,
        "fixed_lambda": 1, "fixed_reference_kind": "original round-0 research anchor, not production g1",
        "old_column_scales_reestimated": False, "added_column_scales": [1]*NEW,
        "records": records,
        "selected_masks": {name: r["mask"] if r is not None else None
                           for name, r in selected.items()},
        "selection": "minimum binary64 objective among KKT-valid faces; ties use smallest mask",
    }
    write_json(directory / "CANDIDATES.json", selection)
    book.progress("ridge_complete", cell=cell)
    vectors = [
        ("original_anchor", anchor),
        ("new_unconstrained_projection", projection_coefficients),
        ("selected_base_ridge", np.asarray(selected["base"]["coefficients"])
         if selected["base"] is not None else None),
        ("selected_augmented_ridge", np.asarray(selected["augmented"]["coefficients"])
         if selected["augmented"] is not None else None),
    ]
    exact = exact_objectives(design, yf, anchor, scales, vectors, alias,
                             saved_fraction(old_result["sse_lower"]), cell, book)
    write_json(directory / "EXACT_OBJECTIVES.json", exact)
    book.progress("exact_audit_complete", cell=cell)
    return {
        "cell_id": cell, "complete": True,
        "alias_group_count": alias_output["group_count"],
        "alias_positive": alias > 0,
        "alias_sse_lower": fraction_record(alias),
        "projection": projection_record,
        "selected_masks": selection["selected_masks"],
        "exact": exact,
        "candidate_records_file": f"cell_{cell}/CANDIDATES.json",
        "technical_phase_success": (projection_record["success"] and
                                    all(r is not None for r in selected.values())),
    }, selection


class BudgetExceeded(BaseException):
    pass


def budget_signal(signum, frame):
    raise BudgetExceeded("resource/lifecycle signal " + str(signum))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-frozen-once", action="store_true", required=True)
    args = parser.parse_args()
    if not args.execute_frozen_once:
        raise SystemExit("explicit one-shot execution argument required")
    if not OUTPUT.is_dir() or not (OUTPUT / "LAUNCH_START.json").is_file():
        raise SystemExit("use the create-only frozen launcher")
    with (OUTPUT / "CORE_STARTED.json").open("x") as handle:
        json.dump({"experiment_id": EXPERIMENT_ID, "pid": os.getpid(),
                   "start_unix_time": time.time()}, handle)
        handle.write("\n")
    signal.signal(signal.SIGXCPU, budget_signal)
    signal.signal(signal.SIGTERM, budget_signal)
    book = Book()
    summaries = []
    candidates = []
    arrays = {}
    before = after = None
    execution_environment = None
    fatal = False
    try:
        before = verify_freeze()
        execution_environment = environment_check()
        write_json(OUTPUT / "INPUTS_BEFORE.json", before)
        raw = (THEORY / "inputs/exact-collocation/inputs/COLLOCATION_ROWS.f64le").read_bytes()
        original = np.frombuffer(raw, dtype="<f8").reshape(32, 80, 4, 9)
        finite(original, "original collocation input")
        regression = json.loads((THEORY / "inputs/research/REGRESSION.json").read_text())
        old_results = json.loads(
            (THEORY / "inputs/exact-collocation/execution-v1/CELL_RESULTS.json").read_text())
        if len(regression["cells"]) != 4 or len(old_results) != 4:
            raise ValueError("expected all four original cells")
        book.progress("preflight_complete")
        for index, cell in enumerate(CELLS):
            try:
                summary, selection = run_cell(
                    cell, index, original, regression["cells"][index],
                    old_results[index], book, arrays)
                summaries.append(summary)
                candidates.append(selection)
            except Exception as error:
                book.error("cell", error, cell=cell)
                summaries.append({"cell_id": cell, "complete": False,
                                  "failure": str(error)})
                book.progress("cell_failed", cell=cell)
        after = verify_freeze()
        write_json(OUTPUT / "INPUTS_AFTER.json", after)
        book.check("all_frozen_files_unchanged", before == after)
        for key, expected in EXPECTED_COUNTS.items():
            book.check("count."+key, book.completed[key] == expected,
                       actual=book.completed[key], expected_if_full=expected,
                       attempted=book.attempted[key])
        book.check("alias.sort_comparisons_bound",
                   book.completed["alias.sort_full_key_comparisons"] <= 122880,
                   actual=book.completed["alias.sort_full_key_comparisons"], upper=122880)
        book.check("four_cells_completed",
                   len(summaries) == 4 and all(s["complete"] for s in summaries))
    except BaseException as error:
        fatal = True
        book.error("fatal", error)
        traceback.print_exc()
    book.progress("core_finalizing", fatal=fatal)
    write_json(OUTPUT / "ARRAY_INDEX.json", arrays)
    write_json(OUTPUT / "CANDIDATES.json", candidates)
    write_json(OUTPUT / "ERRORS.json", book.errors)
    write_json(OUTPUT / "CHECKS.json", book.checks)
    write_json(OUTPUT / "COUNTS.json", {
        "attempted": dict(book.attempted), "completed": dict(book.completed),
        "expected_full_execution": EXPECTED_COUNTS, "operations": book.operations,
        "counter_scope": "declared semantic products/solves; LAPACK internal FLOPs not measured",
        "scientific_native_forwards": 0, "native_law_calls": 0, "body_vjp_jvp": 0,
        "exact_linear_solves": 0, "scientific_cloud_requests": 0,
        "new_targets_generated": 0, "installed_models": 0, "fresh_validation_examples": 0,
    })
    successful = (not fatal and not book.errors and
                  all(check["passed"] for check in book.checks))
    report = {
        "experiment_id": EXPERIMENT_ID, "technical_execution_success": successful,
        "cells_in_protocol_order": summaries, "environment": execution_environment,
        "core_wall_seconds": time.perf_counter()-book.wall_start,
        "core_cpu_seconds": time.process_time()-book.cpu_start,
        "scope": [
            "fixed saved round-0 designs and actual rounded P15 features",
            "exact comparisons evaluate produced binary64 vectors; they do not refit",
            "positive scientific improvement is not required for technical execution success",
            "no new native/free trajectory, task CE, old-task protection or independent validation",
            "P15 requires a new profile; old 166-parameter installer and g4 grants are unchanged",
        ],
    }
    write_json(OUTPUT / "REPORT.json", report)
    excluded = {"stdout.log", "stderr.log", "LAUNCH_START.json",
                "LAUNCH_RESULT.json", "ALL_OUTPUT_MANIFEST.json", "CORE_OUTPUT_MANIFEST.json"}
    entries = []
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file() and path.name not in excluded:
            data = path.read_bytes()
            entries.append({"path": path.relative_to(OUTPUT).as_posix(),
                            "bytes": len(data), "sha256": sha(data)})
    write_json(OUTPUT / "CORE_OUTPUT_MANIFEST.json",
               {"files": entries, "file_count": len(entries),
                "scope": "immutable scientific outputs only; launcher captures its logs afterwards"})
    actual_bytes = sum(p.stat().st_size for p in OUTPUT.rglob("*") if p.is_file())
    print(json.dumps({"technical_execution_success": successful,
                      "output_bytes_before_launcher_receipt": actual_bytes,
                      "output_budget_bytes": MAX_OUTPUT_BYTES,
                      "core_report": "REPORT.json"}), flush=True)
    if actual_bytes > MAX_OUTPUT_BYTES:
        raise SystemExit(2)
    raise SystemExit(0 if successful else 1)


if __name__ == "__main__":
    main()
