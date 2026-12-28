"""General static pre-flight patch verification diagnostics for wsp_toolkit.

Checks rank, L0 sparsity, numerical stability, shape alignment, relative norm
shift, and scale-migration balance without executing any model forward pass.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from .io_ops import list_weight_shapes, load_weight_tensors


def inspect_delta_patch(
    delta_path: str | Path,
    weights_path: str | Path | None = None,
    max_l0: float | None = None,
    max_rank: int | None = None,
) -> dict[str, Any]:
    """Run static pre-flight diagnostics on a candidate `.npz` weight delta.

    Returns a compact JSON-serializable report covering shape compatibility,
    NaN/Inf checks, L0 sparsity, per-tensor numerical rank (evaluated in the
    delta's stored dtype to match float32 rounding behavior), relative Frobenius
    norm shift, and general safety warnings.
    """
    p = Path(delta_path)
    if not p.is_file():
        raise FileNotFoundError(f"Delta file does not exist: {delta_path}")

    base_shapes: dict[str, list[int]] = {}
    total_base_params = 0
    if weights_path is not None:
        idx = list_weight_shapes(weights_path, limit=100_000)
        total_base_params = int(idx["total_params"])
        base_shapes = {t["name"]: t["shape"] for t in idx["tensors"]}

    warnings: list[str] = []
    per_tensor: list[dict[str, Any]] = []
    total_nnz = 0
    max_seen_rank = 0
    any_nonfinite = False
    shape_mismatches: list[str] = []

    with np.load(p, allow_pickle=False) as z:
        keys = list(z.files)
        base_loaded: dict[str, np.ndarray] = {}
        if weights_path is not None:
            present = [k for k in keys if k in base_shapes]
            if present:
                base_loaded = load_weight_tensors(weights_path, present)

        for k in keys:
            arr = z[k]
            nonfinite = bool(not np.all(np.isfinite(arr)))
            if nonfinite:
                any_nonfinite = True
            nnz = int(np.count_nonzero(arr))
            total_nnz += nnz
            frob = float(np.linalg.norm(arr.astype(np.float64)))
            rel_norm: float | None = None
            if k in base_loaded:
                bfrob = float(np.linalg.norm(base_loaded[k].astype(np.float64)))
                rel_norm = frob / max(bfrob, 1e-12)
                if rel_norm > 1.0:
                    warnings.append(f"large_rel_norm:{k}={rel_norm:.3f}")
            if weights_path is not None:
                if k not in base_shapes:
                    shape_mismatches.append(f"unknown_key:{k}")
                elif list(arr.shape) != base_shapes[k]:
                    shape_mismatches.append(f"shape_mismatch:{k}:{list(arr.shape)}!={base_shapes[k]}")

            rank: int | None = None
            if arr.ndim == 2 and nnz > 0 and not nonfinite:
                # Match standard float32 rank tolerance when delta is stored as float32
                rank = int(np.linalg.matrix_rank(arr))
                max_seen_rank = max(max_seen_rank, rank)

            per_tensor.append({
                "name": k,
                "shape": list(arr.shape),
                "dtype": str(arr.dtype),
                "nnz": nnz,
                "frobenius_norm": round(frob, 6),
                "rel_norm_to_base": round(rel_norm, 6) if rel_norm is not None else None,
                "rank": rank,
                "nonfinite": nonfinite,
            })

    if not keys or total_nnz == 0:
        warnings.append("zero_delta")
    if any_nonfinite:
        warnings.append("nan_or_inf_detected")
    if shape_mismatches:
        warnings.extend(shape_mismatches[:8])

    l0_frac = (total_nnz / total_base_params) if total_base_params > 0 else None
    within_l0 = None if (max_l0 is None or l0_frac is None) else bool(l0_frac <= float(max_l0))
    within_rank = None if max_rank is None else bool(max_seen_rank <= int(max_rank))
    if within_l0 is False and within_rank is False:
        warnings.append("exceeds_both_l0_and_rank_budget")
    elif within_l0 is False and max_rank is None:
        warnings.append("exceeds_l0_budget")
    elif within_rank is False and max_l0 is None:
        warnings.append("exceeds_rank_budget")

    return {
        "n_tensors": len(keys),
        "total_nnz": total_nnz,
        "l0_fraction": round(l0_frac, 8) if l0_frac is not None else None,
        "max_rank": max_seen_rank,
        "within_l0_budget": within_l0,
        "within_rank_budget": within_rank,
        "ok": (not any_nonfinite) and (not shape_mismatches) and total_nnz > 0,
        "warnings": warnings,
        "tensors": per_tensor[:32],
        "tensors_truncated": len(per_tensor) > 32,
    }


def check_scale_migration(scales: np.ndarray) -> dict[str, Any]:
    """Summarize SmoothQuant migration scales and flag non-outlier amplification."""
    s = np.asarray(scales, dtype=np.float64).reshape(-1)
    min_s = float(np.min(s))
    med_s = float(np.median(s))
    max_s = float(np.max(s))
    frac_shrunk = float(np.mean(s > 1.0 + 1e-6))
    frac_amplified = float(np.mean(s < 1.0 - 1e-6))
    warnings: list[str] = []
    if min_s < 0.85:
        warnings.append(
            f"non_outlier_amplification:min_scale={min_s:.3f}; consider only_shrink_outliers=True"
        )
    if max_s > 50.0:
        warnings.append(f"extreme_scale_factor:max_scale={max_s:.2f}")
    return {
        "n_channels": int(s.size),
        "min_scale": round(min_s, 4),
        "median_scale": round(med_s, 4),
        "max_scale": round(max_s, 4),
        "frac_shrunk_gt_1": round(frac_shrunk, 4),
        "frac_amplified_lt_1": round(frac_amplified, 4),
        "warnings": warnings,
    }
