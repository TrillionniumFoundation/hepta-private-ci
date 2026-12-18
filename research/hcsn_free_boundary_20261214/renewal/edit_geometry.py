"""Bounded frozen-feature edit diagnostics, independent of HCSN training.

Columns of K0 are protected keys, Ke are edit keys, and R are output changes.
Exact feasibility means feasibility over the rationals represented by the input
binary64 numbers. Fraction elimination never accepts a nonzero conflict using
a residual tolerance. Floating-point candidate quality is reported separately.
This small oracle is not a scalable editor or a foundation-model benchmark.
"""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import platform

import numpy as np
import scipy
from scipy import linalg


def _inputs(k0, ke, residual):
    arrays = []
    for value in (k0, ke, residual):
        raw = np.asarray(value)
        if np.iscomplexobj(raw):
            raise ValueError("real matrices required")
        a = np.asarray(raw, dtype=np.float64)
        if a.ndim != 2 or not np.isfinite(a).all():
            raise ValueError("finite two-dimensional matrices required")
        arrays.append(a)
    k0, ke, residual = arrays
    if (ke.shape[0] < 1 or ke.shape[1] < 1 or residual.shape[0] < 1
            or k0.shape[0] != ke.shape[0] or ke.shape[1] != residual.shape[1]):
        raise ValueError("incompatible matrix shapes")
    if max(ke.shape[0], k0.shape[1] + ke.shape[1], residual.shape[0]) > 32:
        raise ValueError("exact diagnostic limited to 32 features/constraints/outputs")
    return k0, ke, residual


def _exact_system(a, b):
    """Return coefficient rank and any exact nonzero contradictory RHS."""
    n, d = a.shape
    q = b.shape[1]
    rows = [[Fraction(float(x)) for x in row]
            for row in np.concatenate((a, b), axis=1)]
    rank = 0
    for j in range(d):
        pivot = next((i for i in range(rank, n) if rows[i][j] != 0), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        v = rows[rank][j]
        rows[rank] = [x / v for x in rows[rank]]
        for i in range(rank + 1, n):
            v = rows[i][j]
            if v != 0:
                rows[i] = [x - v * y for x, y in zip(rows[i], rows[rank])]
        rank += 1
    for row in rows[rank:]:
        for j in range(q):
            if row[d + j] != 0:
                return rank, str(row[d + j])
    return rank, None


def _metrics(delta, k0, ke, residual):
    with np.errstate(over="raise", invalid="raise"):
        preserved = delta @ k0
        edited = delta @ ke - residual
    metrics = {
        "update_norm": float(linalg.norm(delta.ravel())),
        "preserve_max_abs_error": float(np.max(np.abs(preserved), initial=0.0)),
        "edit_max_abs_error": float(np.max(np.abs(edited), initial=0.0)),
        "edit_error_norm": float(linalg.norm(edited.ravel())),
        "preserve_error_norm": float(linalg.norm(preserved.ravel())),
    }
    if not all(math.isfinite(v) for v in metrics.values()):
        raise FloatingPointError("edit metrics unresolved in binary64")
    return metrics


def exact_edit(k0, ke, residual):
    """Check exact compatibility, then compute a minimum-norm candidate.

    P=I-K0 K0^dagger, A=P Ke. Feasibility is R=R A^dagger A.
    The equivalent augmented linear system is checked with exact elimination.
    Near an unresolved singular direction, feasibility remains true but no
    floating-point candidate is admitted. No tolerance decides compatibility.
    """
    k0, ke, residual = _inputs(k0, ke, residual)
    d, m = ke.shape
    n0, q = k0.shape[1], residual.shape[0]
    rank0, _ = _exact_system(k0.T, np.zeros((n0, 0)))
    rank, conflict = _exact_system(
        np.concatenate((k0, ke), axis=1).T,
        np.concatenate((np.zeros((n0, q)), residual.T), axis=0))
    out = {"algebraically_feasible": conflict is None,
           "exact_preserved_rank": rank0, "exact_joint_rank": rank,
           "exact_projected_rank": rank - rank0, "conflict_rhs": conflict,
           "status": "incompatible", "update": None}
    if conflict is not None:
        return out
    if not np.any(residual != 0):
        delta = np.zeros((q, d))
        out.update(status="zero_update", update=delta.tolist(),
                   **_metrics(delta, k0, ke, residual))
        return out
    u, s0, _ = linalg.svd(k0, full_matrices=True)
    floor = 64 * np.finfo(float).eps * max(d, m, n0)
    if rank0 and s0[rank0 - 1] <= floor * max(float(s0[0]), 1e-300):
        out["status"] = "numerically_unresolved_preserved_space"
        return out
    null = u[:, rank0:]
    a = null.T @ ke
    left, s, right = linalg.svd(a, full_matrices=False)
    ra = rank - rank0
    smallest = float(s[ra - 1]) if ra else 0.0
    scale = float(linalg.norm(ke, 2))
    out.update(projected_smallest_singular_value=smallest,
               geometry_amplification=(1.0 / smallest
                    if smallest >= 1.0 / np.finfo(float).max else None),
               relative_edit_distance=(smallest / scale if scale else 0.0))
    if ra == 0 or smallest <= floor * max(scale, 1e-300):
        out["status"] = "numerically_unresolved_edit_space"
        return out
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            delta = ((residual @ right[:ra].T) / s[:ra]) @ left[:, :ra].T @ null.T
        metrics = _metrics(delta, k0, ke, residual)
    except (FloatingPointError, ValueError):
        out["status"] = "numerically_unresolved_overflow"
        return out
    # Relative qualification also catches loss of an attainable subnormal edit.
    # Neither this threshold nor its result changes exact algebraic feasibility.
    relative = max(metrics["preserve_max_abs_error"], metrics["edit_max_abs_error"]) / float(np.max(np.abs(residual)))
    tol = 256 * np.finfo(float).eps * max(d, m, n0)
    out.update(status=("candidate" if relative <= tol else "numerically_unresolved_residual"),
               relative_constraint_error=relative,
               update=delta.tolist(), **metrics)
    return out


def ridge_edit(k0, ke, residual, ridge=1e-4, preservation_weight=1.0):
    """Solve ||D Ke-R||² + weight ||D K0||² + ridge ||D||².

    Augmented least squares avoids explicitly forming/inverting a Gram matrix.
    This relaxed objective does not imply exact preservation or exact editing.
    An unrepresentable metric or objective raises FloatingPointError.
    """
    k0, ke, residual = _inputs(k0, ke, residual)
    if not math.isfinite(ridge) or ridge <= 0:
        raise ValueError("ridge must be finite and strictly positive")
    if not math.isfinite(preservation_weight) or preservation_weight < 0:
        raise ValueError("preservation weight must be finite and nonnegative")
    d, m = ke.shape
    a = np.vstack((ke.T, math.sqrt(preservation_weight) * k0.T,
                   math.sqrt(ridge) * np.eye(d)))
    b = np.vstack((residual.T, np.zeros((k0.shape[1] + d, residual.shape[0]))))
    with np.errstate(over="raise", invalid="raise"):
        delta = linalg.lstsq(a, b, lapack_driver="gelsd")[0].T
    metrics = _metrics(delta, k0, ke, residual)
    root_objective = math.hypot(metrics["edit_error_norm"],
        math.sqrt(preservation_weight) * metrics["preserve_error_norm"],
        math.sqrt(ridge) * metrics["update_norm"])
    if (not math.isfinite(root_objective)
            or (root_objective == 0 and metrics["update_norm"] > 0)
            or root_objective > math.sqrt(np.finfo(float).max)
            or 0 < root_objective < math.sqrt(float(np.nextafter(0., 1.)))):
        raise FloatingPointError("ridge objective unresolved in binary64")
    return {"ridge": ridge, "preservation_weight": preservation_weight,
            "update": delta.tolist(), **metrics,
            "objective": root_objective * root_objective}


def run_experiments():
    eye = np.eye(4)
    k0, residual = eye[:, :2], np.array([[1.0], [-0.25]])
    angles = [math.pi / 2, .1, .01, 1e-4, 1e-6, 1e-8, 1e-10, 1e-12, 1e-14, 0.0]
    sweep = []
    for angle in angles:
        ke = (math.cos(angle) * eye[:, 0] + math.sin(angle) * eye[:, 2])[:, None]
        exact = exact_edit(k0, ke, residual)
        sweep.append({"angle_radians": angle, "exact": exact,
                      "theoretical_minimum_norm": (float(linalg.norm(residual))
                        / abs(math.sin(angle)) if angle else None),
                      "ridge": [ridge_edit(k0, ke, residual, eta, 100.0)
                                for eta in (1e-6, 1e-3, .1)]})
    conflicts = [{"requested_change": value,
                  "result": exact_edit(eye, eye[:, :1], [[value]])}
                 for value in (1.0, 1e-12, 1e-100, 1e-300, float(np.nextafter(0., 1.)))]
    edit = exact_edit(k0, eye[:, 2:3], [[1.0]])
    delta = np.asarray(edit["update"])
    return {"schema": "hcsn-edit-geometry-v1",
            "scope": "Frozen linear features only; no base-model training, GPU or energy result.",
            "exact_input_semantics": "Finite input binary64 numbers interpreted as exact rational numbers.",
            "versions": {"python": platform.python_version(), "numpy": np.__version__,
                         "scipy": scipy.__version__},
            "angle_sweep": sweep, "full_span_nonzero_conflicts": conflicts,
            "full_span_zero": exact_edit(eye, eye[:, :1], [[0.0]]),
            "dependent_edit_tiny_conflict": exact_edit(
                k0, np.column_stack((eye[:, 2], eye[:, 2])), [[0.0, 1e-300]]),
            "span_only_retention": {"protected_error": edit["preserve_max_abs_error"],
                "unprotected_key_output_change": float((delta @ (eye[:, 0] + eye[:, 2]))[0])}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(run_experiments(), indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
