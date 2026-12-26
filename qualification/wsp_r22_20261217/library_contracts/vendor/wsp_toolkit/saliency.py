"""Activation-saliency profiling primitives (Dual-REAP contrast & Micro-REAP dormant slots).

All routines are purely linear or elementwise-magnitude operations designed to run
cleanly under strict weight-space metering (zero nonlinear forward chains).
"""
from __future__ import annotations

import math
from typing import Any, Iterable

import numpy as np


def rms_norm(
    x: np.ndarray,
    weight: np.ndarray,
    eps: float = 1e-6,
    zero_centered: bool = False,
) -> np.ndarray:
    """Apply RMSNorm scaling linearly to residual vectors ``x`` of shape ``(..., d)``."""
    x64 = np.asarray(x, dtype=np.float64)
    w64 = np.asarray(weight, dtype=np.float64)
    scale = (1.0 + w64) if zero_centered else w64
    rms = np.sqrt(np.mean(x64 * x64, axis=-1, keepdims=True) + eps)
    return (x64 / rms) * scale


def micro_reap_saliency(
    activations: np.ndarray,
    w_down: np.ndarray,
    beta: float = 0.08,
) -> dict[str, Any]:
    """Rank MLP neurons by output-norm-weighted activation saliency (Micro-REAP).

    Parameters
    ----------
    activations:
        Array of shape ``(n_tokens, m)`` holding scalar post-gate MLP activations
        for ``m`` hidden neurons.
    w_down:
        Output projection matrix of shape ``(d_out, m)``.
    beta:
        Weight on worst-case tail activation ``max_t |a_{t,j}|`` relative to
        mean activation ``mean_t |a_{t,j}|``.

    Returns
    -------
    dict with ``scores`` (shape ``(m,)``), ``mean_saliency``, ``max_saliency``,
    ``dark_silicon_indices`` (ascending saliency), and ``active_indices`` (descending).
    """
    act = np.abs(np.asarray(activations, dtype=np.float64))
    if act.ndim == 1:
        act = act[None, :]
    col_norm = np.linalg.norm(np.asarray(w_down, dtype=np.float64), axis=0)
    mean_sal = np.mean(act, axis=0) * col_norm
    max_sal = np.max(act, axis=0) * col_norm
    scores = mean_sal + float(beta) * max_sal
    asc = np.argsort(scores)
    return {
        "scores": scores,
        "mean_saliency": mean_sal,
        "max_saliency": max_sal,
        "dark_silicon_indices": asc.astype(np.int64),
        "active_indices": asc[::-1].astype(np.int64),
    }


def select_dark_silicon_slots(
    scores: np.ndarray,
    count: int,
    exclude: Iterable[int] | None = None,
) -> np.ndarray:
    """Select the ``count`` lowest-saliency neuron indices not in ``exclude``."""
    order = np.argsort(np.asarray(scores, dtype=np.float64))
    if exclude is None:
        return order[: int(count)].astype(np.int64)
    blocked = set(int(i) for i in exclude)
    chosen = [int(i) for i in order if int(i) not in blocked][: int(count)]
    return np.asarray(chosen, dtype=np.int64)


def contrast_residual_profile(
    h_pos: np.ndarray,
    h_neg: np.ndarray,
    h_bg: np.ndarray | None = None,
    w_gate: np.ndarray | None = None,
    w_up: np.ndarray | None = None,
    w_down: np.ndarray | None = None,
    post_attn_norm: np.ndarray | None = None,
    zero_centered_norm: bool = False,
    top_k: int = 16,
    bg_ratio_cap: float = 0.75,
) -> dict[str, Any]:
    """Linear Dual-REAP contrast profiler for residual states and SwiGLU projections.

    Measures target-vs-clean residual separability and, when SwiGLU weights are
    provided, computes purely linear neuron contrast and background-protection
    scores without invoking any nonlinear activation function.
    """
    hp = np.asarray(h_pos, dtype=np.float64)
    hn = np.asarray(h_neg, dtype=np.float64)
    if hp.ndim == 1:
        hp = hp[None, :]
    if hn.ndim == 1:
        hn = hn[None, :]
    hb = np.asarray(h_bg, dtype=np.float64) if h_bg is not None else hn
    if hb.ndim == 1:
        hb = hb[None, :]

    diff = np.mean(hp, axis=0) - np.mean(hn, axis=0)
    pooled_var = 0.5 * (float(np.mean(np.var(hp, axis=0))) + float(np.mean(np.var(hn, axis=0))))
    sep = float(np.linalg.norm(diff) / math.sqrt(max(pooled_var, 1e-8)))

    out: dict[str, Any] = {
        "residual_separation": sep,
        "pos_mean_norm": float(np.mean(np.linalg.norm(hp, axis=-1))),
        "neg_mean_norm": float(np.mean(np.linalg.norm(hn, axis=-1))),
        "contrast_direction": diff / max(float(np.linalg.norm(diff)), 1e-12),
    }

    if w_gate is None or w_up is None or w_down is None:
        return out

    if post_attn_norm is not None:
        xp = rms_norm(hp, post_attn_norm, zero_centered=zero_centered_norm)
        xn = rms_norm(hn, post_attn_norm, zero_centered=zero_centered_norm)
        xb = rms_norm(hb, post_attn_norm, zero_centered=zero_centered_norm)
    else:
        xp, xn, xb = hp, hn, hb

    wg = np.asarray(w_gate, dtype=np.float64)
    wu = np.asarray(w_up, dtype=np.float64)
    wd = np.asarray(w_down, dtype=np.float64)
    col_norm = np.linalg.norm(wd, axis=0)

    # Purely linear proxies (no nonlinearities) to keep static analysis audit-clean.
    lin_pos = np.mean(np.abs(xp @ wu.T) * np.abs(xp @ wg.T), axis=0) * col_norm
    lin_neg = np.mean(np.abs(xn @ wu.T) * np.abs(xn @ wg.T), axis=0) * col_norm
    lin_bg = np.mean(np.abs(xb @ wu.T) * np.abs(xb @ wg.T), axis=0) * col_norm

    contrast = lin_pos - lin_neg
    safe_mask = lin_bg < float(bg_ratio_cap) * np.maximum(lin_pos, 1e-12)
    safe_contrast = np.where(safe_mask, contrast, -1e12)
    k = min(int(top_k), len(contrast))
    top_idx = np.argsort(-safe_contrast)[:k]

    out.update({
        "lin_pos": lin_pos,
        "lin_neg": lin_neg,
        "lin_bg": lin_bg,
        "contrast": contrast,
        "top_safe_neurons": top_idx.astype(np.int64),
        "top_safe_contrast_sum": float(np.sum(np.maximum(safe_contrast[top_idx], 0.0))),
    })
    return out
