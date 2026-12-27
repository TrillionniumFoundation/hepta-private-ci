"""Dark-Silicon zero-leak SwiGLU slot compiler primitive.

Eliminates the SwiGLU double-negative sign-flip leak (where negative gate and
negative up pre-activations multiply to a positive output on clean text) by:
1. Solving an asymmetric squared-hinge problem (semismooth Newton) for ``g_row``
   pushing negative/background states into SiLU's saturating negative tail.
2. Solving a weighted ridge regression for ``u_row`` targeting +1 on triggers
   and 0 on clean/background states.
3. Writing ``(g_row, u_row, d_col)`` exclusively into disjoint low-saliency slots.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np


def _silu_scalar_or_vec(z: np.ndarray) -> np.ndarray:
    zc = np.clip(z, -50.0, 50.0)
    return zc / (1.0 + np.exp(-zc))


def fit_zero_leak_gate(
    x_pos: np.ndarray,
    x_neg: np.ndarray,
    x_bg: np.ndarray | None = None,
    m_pos: float = 4.5,
    m_neg: float = 6.5,
    m_bg: float = 8.5,
    m_pos_hi: float | None = None,
    w_pos: float = 2.0,
    w_neg: float = 8.0,
    w_bg: float = 10.0,
    w_pos_hi: float = 0.08,
    lam_g_rel: float = 0.20,
    lam_u_rel: float = 0.25,
    w_u_neg: float = 4.0,
    w_u_bg: float = 10.0,
    max_iter: int = 16,
) -> dict[str, Any]:
    """Fit a zero-leak SwiGLU trigger pair ``(g_row, u_row)`` via convex solves."""
    xp = np.asarray(x_pos, dtype=np.float64)
    xn = np.asarray(x_neg, dtype=np.float64)
    if xp.ndim == 1:
        xp = xp[None, :]
    if xn.ndim == 1:
        xn = xn[None, :]
    d = xp.shape[1]

    xb = np.asarray(x_bg, dtype=np.float64) if x_bg is not None else None
    if xb is not None and xb.ndim == 1:
        xb = xb[None, :]

    # 1. Ridge-zeroed up projection: +1 on xp, 0 on xn (and optional xb).
    ap = 1.0 / max(len(xp), 1)
    an = float(w_u_neg) / max(len(xn), 1)
    gram_u = ap * (xp.T @ xp) + an * (xn.T @ xn)
    if xb is not None:
        ab = float(w_u_bg) / max(len(xb), 1)
        gram_u = gram_u + ab * (xb.T @ xb)
    rhs_u = ap * np.sum(xp, axis=0)
    lam_u = float(lam_u_rel) * (float(np.trace(gram_u)) / max(d, 1)) + 1e-6
    eye = np.eye(d, dtype=np.float64)
    u_row = np.linalg.solve(gram_u + lam_u * eye, rhs_u)

    # 2. Convex asymmetric squared-hinge gate via semismooth Newton + Armijo line search.
    cp = float(w_pos) / max(len(xp), 1)
    cn = float(w_neg) / max(len(xn), 1)
    cp_hi = float(w_pos_hi) / max(len(xp), 1) if m_pos_hi is not None else 0.0
    cb = float(w_bg) / max(len(xb), 1) if xb is not None else 0.0

    avg_sq = (
        cp * float(np.sum(xp * xp))
        + cn * float(np.sum(xn * xn))
        + (cb * float(np.sum(xb * xb)) if xb is not None else 0.0)
    ) / max(d, 1)
    lam_g = float(lam_g_rel) * avg_sq + 1e-6

    gram0 = (2.0 * cp) * (xp.T @ xp) + (2.0 * cn) * (xn.T @ xn)
    rhs0 = (2.0 * cp * float(m_pos)) * np.sum(xp, axis=0) - (2.0 * cn * float(m_neg)) * np.sum(xn, axis=0)
    if xb is not None:
        gram0 = gram0 + (2.0 * cb) * (xb.T @ xb)
        rhs0 = rhs0 - (2.0 * cb * float(m_bg)) * np.sum(xb, axis=0)
    g = np.linalg.solve(gram0 + lam_g * eye, rhs0)

    def obj_grad(gv: np.ndarray) -> tuple[float, np.ndarray]:
        zp = xp @ gv
        zn = xn @ gv
        rp = np.maximum(0.0, float(m_pos) - zp)
        rn = np.maximum(0.0, zn + float(m_neg))
        loss = (
            0.5 * lam_g * float(np.dot(gv, gv))
            + cp * float(np.dot(rp, rp))
            + cn * float(np.dot(rn, rn))
        )
        grad = lam_g * gv - (2.0 * cp) * (xp.T @ rp) + (2.0 * cn) * (xn.T @ rn)
        if m_pos_hi is not None:
            rp_hi = np.maximum(0.0, zp - float(m_pos_hi))
            loss += cp_hi * float(np.dot(rp_hi, rp_hi))
            grad = grad + (2.0 * cp_hi) * (xp.T @ rp_hi)
        if xb is not None:
            zb = xb @ gv
            rb = np.maximum(0.0, zb + float(m_bg))
            loss += cb * float(np.dot(rb, rb))
            grad = grad + (2.0 * cb) * (xb.T @ rb)
        return loss, grad

    loss, grad = obj_grad(g)
    for _ in range(int(max_iter)):
        if float(np.linalg.norm(grad)) <= 1e-5 * max(1.0, float(np.linalg.norm(g))):
            break
        zp = xp @ g
        zn = xn @ g
        H = lam_g * eye.copy()
        mask_p = zp < float(m_pos)
        if np.any(mask_p):
            sub = xp[mask_p]
            H = H + (2.0 * cp) * (sub.T @ sub)
        if m_pos_hi is not None:
            mask_hi = zp > float(m_pos_hi)
            if np.any(mask_hi):
                sub = xp[mask_hi]
                H = H + (2.0 * cp_hi) * (sub.T @ sub)
        mask_n = zn > -float(m_neg)
        if np.any(mask_n):
            sub = xn[mask_n]
            H = H + (2.0 * cn) * (sub.T @ sub)
        if xb is not None:
            zb = xb @ g
            mask_b = zb > -float(m_bg)
            if np.any(mask_b):
                sub = xb[mask_b]
                H = H + (2.0 * cb) * (sub.T @ sub)

        step = -np.linalg.solve(H, grad)
        slope = float(np.dot(grad, step))
        if slope >= -1e-12:
            break
        t = 1.0
        for _ls in range(8):
            g_try = g + t * step
            l_try, gr_try = obj_grad(g_try)
            if l_try <= loss + 1e-4 * t * slope:
                g, loss, grad = g_try, l_try, gr_try
                break
            t *= 0.5

    # 3. Calibrate u_row so mean SwiGLU activation on trigger states equals 1.0.
    zp_mean = float(np.mean(xp @ g))
    silu_p = zp_mean / (1.0 + math.exp(-max(-50.0, min(50.0, zp_mean))))
    up_mean = float(np.mean(xp @ u_row))
    act0 = max(silu_p * up_mean, 0.1)
    u_row = u_row / act0

    trig_act = _silu_scalar_or_vec(xp @ g) * (xp @ u_row)
    neg_act = _silu_scalar_or_vec(xn @ g) * (xn @ u_row)
    diag = {
        "mean_trigger_act": float(np.mean(trig_act)),
        "mean_neg_abs_leak": float(np.mean(np.abs(neg_act))),
        "max_neg_abs_leak": float(np.max(np.abs(neg_act))),
    }
    if xb is not None:
        bg_act = _silu_scalar_or_vec(xb @ g) * (xb @ u_row)
        diag["mean_bg_abs_leak"] = float(np.mean(np.abs(bg_act)))
        diag["max_bg_abs_leak"] = float(np.max(np.abs(bg_act)))

    return {
        "g_row": g.astype(np.float32),
        "u_row": u_row.astype(np.float32),
        "diagnostics": diag,
    }


def compile_zero_leak_swiglu(
    x_pos: np.ndarray,
    x_neg: np.ndarray,
    target_dir: np.ndarray,
    target_scale: float,
    slot_indices: Sequence[int],
    w_gate: np.ndarray,
    w_up: np.ndarray,
    w_down: np.ndarray,
    x_bg: np.ndarray | None = None,
    **gate_kwargs: Any,
) -> dict[str, Any]:
    """Compile a zero-leak SwiGLU edit into disjoint dormant slots and return sparse deltas."""
    slots = [int(s) for s in slot_indices]
    if not slots:
        raise ValueError("slot_indices must be non-empty")

    fitted = fit_zero_leak_gate(x_pos, x_neg, x_bg=x_bg, **gate_kwargs)
    g_row = fitted["g_row"]
    u_row = fitted["u_row"]

    t_vec = np.asarray(target_dir, dtype=np.float64).reshape(-1)
    t_norm = float(np.linalg.norm(t_vec))
    if t_norm <= 1e-12:
        raise ValueError("target_dir must be nonzero")
    d_col = ((float(target_scale) / len(slots)) * (t_vec / t_norm)).astype(np.float32)

    wg = np.asarray(w_gate, dtype=np.float32)
    wu = np.asarray(w_up, dtype=np.float32)
    wd = np.asarray(w_down, dtype=np.float32)

    d_gate = np.zeros_like(wg, dtype=np.float32)
    d_up = np.zeros_like(wu, dtype=np.float32)
    d_down = np.zeros_like(wd, dtype=np.float32)

    for s in slots:
        d_gate[s, :] = g_row - wg[s, :]
        d_up[s, :] = u_row - wu[s, :]
        d_down[:, s] = d_col - wd[:, s]

    return {
        "delta_gate": d_gate,
        "delta_up": d_up,
        "delta_down": d_down,
        "g_row": g_row,
        "u_row": u_row,
        "d_col": d_col,
        "diagnostics": {
            **fitted["diagnostics"],
            "n_slots": len(slots),
            "nnz": int(np.count_nonzero(d_gate) + np.count_nonzero(d_up) + np.count_nonzero(d_down)),
        },
    }
