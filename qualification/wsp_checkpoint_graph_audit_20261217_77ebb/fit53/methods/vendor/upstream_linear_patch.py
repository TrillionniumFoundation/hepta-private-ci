"""Null-space constrained linear patching and attention-head projection patching."""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def nullspace_linear_patch(
    k_edit: np.ndarray,
    v_delta: np.ndarray,
    k_bg: np.ndarray | None = None,
    null_frac: float = 0.35,
    ridge: float = 1e-2,
    max_rank: int | None = None,
) -> dict[str, Any]:
    """Compute a minimum-norm linear weight patch ``Delta W`` (``d_out x d_in``)
    such that ``Delta W @ k_edit^T ≈ v_delta^T`` while minimizing drift on ``k_bg``.

    Parameters
    ----------
    k_edit:
        Edit input keys of shape ``(n_edit, d_in)``.
    v_delta:
        Desired output deltas of shape ``(n_edit, d_out)``.
    k_bg:
        Optional background input states of shape ``(n_bg, d_in)`` to preserve.
    null_frac:
        Fraction of smallest-eigenvalue eigenvectors of ``k_bg^T k_bg`` defining the
        null-space projector ``P``. Set to ``0.0`` for MEMIT-style covariance ridge.
    ridge:
        Diagonal damping relative to mean eigenvalue.
    max_rank:
        Optional SVD rank truncation cap.
    """
    ke = np.asarray(k_edit, dtype=np.float64)
    vd = np.asarray(v_delta, dtype=np.float64)
    if ke.ndim == 1:
        ke = ke[None, :]
    if vd.ndim == 1:
        vd = vd[None, :]
    n_edit, d_in = ke.shape

    if k_bg is not None and len(k_bg) > 0:
        kb = np.asarray(k_bg, dtype=np.float64)
        if kb.ndim == 1:
            kb = kb[None, :]
        cov = (kb.T @ kb) / max(len(kb), 1)
        scale = float(np.trace(cov)) / max(d_in, 1)
        if null_frac > 0.0:
            evals, evecs = np.linalg.eigh(cov)
            n_null = max(1, min(d_in, int(round(float(null_frac) * d_in))))
            u_null = evecs[:, :n_null]
            # Project edit keys onto the low-variance subspace
            k_proj = (ke @ u_null) @ u_null.T
            gram = k_proj @ k_proj.T + (float(ridge) * max(scale, 1e-6) + 1e-8) * np.eye(n_edit)
            coeffs = np.linalg.solve(gram, vd)
            dw = coeffs.T @ k_proj
        else:
            reg = float(ridge) * max(scale, 1e-6) + 1e-8
            m_inv_k = np.linalg.solve(cov + reg * np.eye(d_in), ke.T)  # (d_in, n_edit)
            gram = ke @ m_inv_k + 1e-8 * np.eye(n_edit)
            dw = (np.linalg.solve(gram, vd).T) @ m_inv_k.T
    else:
        gram = ke @ ke.T + float(ridge) * np.eye(n_edit)
        dw = np.linalg.solve(gram, vd).T @ ke

    if max_rank is not None and int(max_rank) < min(dw.shape):
        u, s, vt = np.linalg.svd(dw, full_matrices=False)
        r = int(max_rank)
        dw = (u[:, :r] * s[:r]) @ vt[:r, :]

    pred = ke @ dw.T
    rel_err = float(np.linalg.norm(pred - vd) / max(float(np.linalg.norm(vd)), 1e-12))
    bg_drift = 0.0
    if k_bg is not None and len(k_bg) > 0:
        kb = np.asarray(k_bg, dtype=np.float64)
        bg_drift = float(np.mean(np.linalg.norm(kb @ dw.T, axis=-1)))

    return {
        "delta_w": dw.astype(np.float32),
        "diagnostics": {
            "edit_rel_err": rel_err,
            "bg_mean_output_norm": bg_drift,
            "delta_frobenius_norm": float(np.linalg.norm(dw)),
        },
    }


def attention_head_patch(
    weight: np.ndarray,
    head_indices: Sequence[int],
    n_heads: int,
    head_dim: int,
    scale_factors: Sequence[float] | None = None,
    mode: str = "o_proj",
    custom_blocks: dict[int, np.ndarray] | None = None,
) -> np.ndarray:
    """Build a strictly head-localized delta for ``o_proj`` (columns) or ``q/k/v_proj`` (rows).

    Modifies only slices belonging to ``head_indices`` while keeping every other head
    identically zero in the returned delta.
    """
    w = np.asarray(weight, dtype=np.float32)
    dw = np.zeros_like(w, dtype=np.float32)
    heads = [int(h) for h in head_indices]
    if scale_factors is not None and len(scale_factors) != len(heads):
        raise ValueError("scale_factors must match length of head_indices")

    for i, h in enumerate(heads):
        if not (0 <= h < int(n_heads)):
            raise ValueError(f"head index {h} out of range [0, {n_heads})")
        s0, s1 = h * int(head_dim), (h + 1) * int(head_dim)
        if custom_blocks is not None and h in custom_blocks:
            blk = np.asarray(custom_blocks[h], dtype=np.float32)
            if mode == "o_proj":
                dw[:, s0:s1] = blk
            else:
                dw[s0:s1, :] = blk
        elif scale_factors is not None:
            factor = float(scale_factors[i]) - 1.0
            if mode == "o_proj":
                dw[:, s0:s1] = factor * w[:, s0:s1]
            else:
                dw[s0:s1, :] = factor * w[s0:s1, :]
        else:
            # Default: zero-ablate the selected head slice cleanly
            if mode == "o_proj":
                dw[:, s0:s1] = -w[:, s0:s1]
            else:
                dw[s0:s1, :] = -w[s0:s1, :]
    return dw
