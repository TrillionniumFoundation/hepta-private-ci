"""Basis-invariant static weight forensics primitives (READ track diagnostics).

All routines operate strictly on static parameter matrices (zero forward passes,
zero nonlinear activation chains).
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def rope_positional_kernel(
    w_q: np.ndarray,
    w_k: np.ndarray,
    max_delta: int = 16,
    base: float = 10000.0,
) -> dict[str, Any]:
    """Compute the basis-invariant isotropic RoPE positional kernel for one or more heads.

    Parameters
    ----------
    w_q, w_k:
        Query and key projection matrices of shape ``(H, dh, d)`` or ``(dh, d)``.
    max_delta:
        Maximum relative token lag ``Delta in {0, 1, ..., max_delta}`` to evaluate.
    base:
        RoPE inverse-frequency base.

    Returns
    -------
    dict with ``deltas`` (``(max_delta+1,)``), ``kernels`` (``(H, max_delta+1)``),
    ``peak_lag`` (``(H,)``), and ``prev_token_margin`` (``f[1] - max(f[0], f[2:])``).
    """
    q = np.asarray(w_q, dtype=np.float64)
    k = np.asarray(w_k, dtype=np.float64)
    squeezed = False
    if q.ndim == 2:
        q = q[None, :, :]
        k = k[None, :, :]
        squeezed = True

    n_heads, dh, _ = q.shape
    thetas = float(base) ** (-np.arange(0, dh, 2, dtype=np.float64) / float(dh))
    deltas = np.arange(0, int(max_delta) + 1, dtype=np.float64)
    phi = -np.outer(deltas, thetas)  # (n_d, dh/2)
    cos_p = np.cos(phi)
    sin_p = np.sin(phi)

    kernels = np.zeros((n_heads, len(deltas)), dtype=np.float64)
    prev_margin = np.zeros(n_heads, dtype=np.float64)
    peak_lag = np.zeros(n_heads, dtype=np.int64)

    for h in range(n_heads):
        qh, kh = q[h], k[h]
        q0, q1 = qh[0::2], qh[1::2]
        k0, k1 = kh[0::2], kh[1::2]
        same = np.sum(q0 * k0, axis=1) + np.sum(q1 * k1, axis=1)
        cross = np.sum(q1 * k0, axis=1) - np.sum(q0 * k1, axis=1)
        f = cos_p @ same + sin_p @ cross
        denom = float(np.linalg.norm(qh) * np.linalg.norm(kh)) + 1e-12
        f = f / denom
        kernels[h] = f
        peak_lag[h] = int(np.argmax(f))
        if len(f) >= 3:
            prev_margin[h] = float(f[1] - max(float(f[0]), float(np.max(f[2:]))))
        elif len(f) == 2:
            prev_margin[h] = float(f[1] - f[0])

    if squeezed:
        return {
            "deltas": deltas.astype(np.int64),
            "kernels": kernels[0],
            "peak_lag": int(peak_lag[0]),
            "prev_token_margin": float(prev_margin[0]),
        }
    return {
        "deltas": deltas.astype(np.int64),
        "kernels": kernels,
        "peak_lag": peak_lag,
        "prev_token_margin": prev_margin,
    }


def _rotate_pairs(m: np.ndarray, delta: float, base: float = 10000.0) -> np.ndarray:
    """Apply 2x2 RoPE pair rotation by ``-delta * theta_i`` to rows of ``m`` (``(dh, d)``)."""
    dh = m.shape[0]
    thetas = float(base) ** (-np.arange(0, dh, 2, dtype=np.float64) / float(dh))
    phi = -float(delta) * thetas
    c = np.cos(phi)[:, None]
    s = np.sin(phi)[:, None]
    out = np.empty_like(m, dtype=np.float64)
    out[0::2] = c * m[0::2] - s * m[1::2]
    out[1::2] = s * m[0::2] + c * m[1::2]
    return out


def ov_qk_composition_matrix(
    w_q_layers: Sequence[np.ndarray],
    w_k_layers: Sequence[np.ndarray],
    w_v_layers: Sequence[np.ndarray],
    w_o_layers: Sequence[np.ndarray],
    rope_delta: float = 0.0,
    base: float = 10000.0,
) -> dict[str, Any]:
    """Compute basis-invariant K-composition and Q-composition scores across all layer/head pairs.

    For an earlier head ``(l1, h1)`` with OV circuit ``OV = W_O[l1,h1] @ W_V[l1,h1]`` and
    a later head ``(l2, h2)`` (``l2 > l1``) with query/key ``W_Q, W_K`` (optionally RoPE-rotated
    by ``rope_delta``), measures normalized Frobenius alignment and signed trace alignment
    between ``W_Q^T R(-delta) W_K @ OV`` (K-composition) and ``OV^T @ W_Q^T R(-delta) W_K``
    (Q-composition), both invariant to arbitrary orthogonal residual-stream rotations.
    """
    n_layers = len(w_q_layers)
    n_heads = np.asarray(w_q_layers[0]).shape[0]

    ov_mats = []
    for l in range(n_layers):
        wv = np.asarray(w_v_layers[l], dtype=np.float64)
        wo = np.asarray(w_o_layers[l], dtype=np.float64)
        layer_ovs = []
        for h in range(n_heads):
            ov = wo[h] @ wv[h]
            layer_ovs.append((ov, float(np.linalg.norm(ov)) + 1e-12))
        ov_mats.append(layer_ovs)

    k_comp_trace = np.zeros((n_layers, n_heads, n_layers, n_heads), dtype=np.float64)
    k_comp_frob = np.zeros((n_layers, n_heads, n_layers, n_heads), dtype=np.float64)
    q_comp_frob = np.zeros((n_layers, n_heads, n_layers, n_heads), dtype=np.float64)

    for l2 in range(1, n_layers):
        wq2 = np.asarray(w_q_layers[l2], dtype=np.float64)
        wk2 = np.asarray(w_k_layers[l2], dtype=np.float64)
        for h2 in range(n_heads):
            q_mat = wq2[h2]
            k_mat = _rotate_pairs(wk2[h2], rope_delta, base) if rope_delta != 0.0 else wk2[h2]
            qk = q_mat.T @ k_mat
            qk_norm = float(np.linalg.norm(qk)) + 1e-12
            for l1 in range(l2):
                for h1 in range(n_heads):
                    ov, ov_norm = ov_mats[l1][h1]
                    # K-composition: query at t attends to key written by earlier OV at s
                    # Signed trace tr(Q^T R K OV) / (||QK|| ||OV||) detects copying/induction!
                    tr_val = float(np.sum(qk * ov.T)) / (qk_norm * ov_norm)
                    k_comp_trace[l2, h2, l1, h1] = tr_val
                    k_comp_frob[l2, h2, l1, h1] = float(np.linalg.norm(qk @ ov)) / (qk_norm * ov_norm)
                    q_comp_frob[l2, h2, l1, h1] = float(np.linalg.norm(ov.T @ qk)) / (qk_norm * ov_norm)

    return {
        "k_comp_trace": k_comp_trace,
        "k_comp_frob": k_comp_frob,
        "q_comp_frob": q_comp_frob,
        "max_k_comp_trace_per_head": np.max(k_comp_trace, axis=(2, 3)),
        "max_k_comp_frob_per_head": np.max(k_comp_frob, axis=(2, 3)),
    }


def gram_spectral_profile(matrix: np.ndarray, mode: str = "input") -> dict[str, float]:
    """Compute rotation- and permutation-invariant spectral diagnostics of a weight matrix.

    Parameters
    ----------
    matrix:
        2D array of shape ``(d_out, d_in)``.
    mode:
        ``"input"`` analyzes ``M^T M`` (invariant to left orthogonal/permutation transforms);
        ``"output"`` analyzes ``M M^T``.
    """
    m = np.asarray(matrix, dtype=np.float64)
    if m.ndim != 2:
        m = m.reshape(m.shape[0], -1)
    gram = (m.T @ m) if mode == "input" else (m @ m.T)
    evals = np.maximum(np.linalg.eigvalsh(gram), 0.0)
    total = float(np.sum(evals))
    if total <= 1e-18:
        return {
            "energy": 0.0,
            "participation_ratio": 0.0,
            "entropy_rank": 0.0,
            "stable_rank": 0.0,
            "bulk_median": 0.0,
            "excess_participation_ratio": 0.0,
            "top1_frac": 0.0,
            "top4_frac": 0.0,
            "top16_frac": 0.0,
        }
    spec = evals / total
    bulk = float(np.median(spec[: max(1, len(spec) // 2)]))
    excess = np.maximum(spec - bulk, 0.0)

    def _ranks(vals: np.ndarray) -> tuple[float, float]:
        mass = float(np.sum(vals))
        if mass <= 1e-18:
            return 0.0, 0.0
        p = vals[vals > 0.0] / mass
        pr = float(1.0 / np.sum(p * p))
        ent = float(np.exp(-np.sum(p * np.log(p))))
        return pr, ent

    pr, ent = _ranks(spec)
    ex_pr, _ = _ranks(excess)
    return {
        "energy": total,
        "participation_ratio": pr,
        "entropy_rank": ent,
        "stable_rank": float(total / max(float(evals[-1]), 1e-18)),
        "bulk_median": bulk,
        "excess_participation_ratio": ex_pr,
        "top1_frac": float(np.sum(spec[-1:])),
        "top4_frac": float(np.sum(spec[-min(4, len(spec)) :])),
        "top16_frac": float(np.sum(spec[-min(16, len(spec)) :])),
    }


def delta_svd_forensics(delta_w: np.ndarray, top_k: int = 8) -> dict[str, Any]:
    """Decompose a weight update or weight matrix via SVD for rank and outlier diagnostics."""
    m = np.asarray(delta_w, dtype=np.float64)
    if m.ndim != 2:
        m = m.reshape(m.shape[0], -1)
    u, s, vt = np.linalg.svd(m, full_matrices=False)
    s2 = s * s
    total = float(np.sum(s2)) + 1e-18
    p = s2 / total
    p_pos = p[p > 0.0]
    k = min(int(top_k), len(s))
    row_norms = np.linalg.norm(m, axis=1)
    col_norms = np.linalg.norm(m, axis=0)
    return {
        "frobenius_norm": float(np.sqrt(total)),
        "singular_values_top_k": s[:k],
        "energy_frac_top_k": float(np.sum(s2[:k]) / total),
        "effective_rank": float(np.exp(-np.sum(p_pos * np.log(p_pos)))) if len(p_pos) else 0.0,
        "stable_rank": float(total / max(float(s2[0]), 1e-18)) if len(s2) else 0.0,
        "left_vectors_top_k": u[:, :k],
        "right_vectors_top_k": vt[:k, :],
        "top_row_indices": np.argsort(-row_norms)[:k].astype(np.int64),
        "top_col_indices": np.argsort(-col_norms)[:k].astype(np.int64),
        "row_norm_max_over_median": float(np.max(row_norms) / (float(np.median(row_norms)) + 1e-12)),
        "col_norm_max_over_median": float(np.max(col_norms) / (float(np.median(col_norms)) + 1e-12)),
    }
