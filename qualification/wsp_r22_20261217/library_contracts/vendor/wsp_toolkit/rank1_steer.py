"""Protected residual-reading rank-1 weight steering primitive.

Computes a rank-1 update ``delta_w = outer(u, v)`` for a residual-reading MLP
projection (such as SwiGLU ``up_proj``) using:
1. A weighted dual ridge discriminant ``v`` separating target from clean/background states.
2. A background-activity-protected weighted minimum-norm ridge steering vector ``u``
   mapped through the linearized output projection toward ``target_dir``.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from .saliency import contrast_residual_profile, rms_norm


def residual_rank1_edit(
    h_pos: np.ndarray,
    h_neg: np.ndarray,
    h_bg: np.ndarray | None = None,
    w_gate: np.ndarray | None = None,
    w_up: np.ndarray | None = None,
    w_down: np.ndarray | None = None,
    target_dir: np.ndarray | None = None,
    post_attn_norm: np.ndarray | None = None,
    zero_centered_norm: bool = False,
    alpha: float = 0.90,
    target_norm: float | None = None,
    gate_ridge_frac: float = 0.12,
    out_ridge_frac: float = 0.20,
    bg_protect_strength: float = 0.50,
    neg_weight: float = 2.5,
    pos_gate_slope: float = 0.72,
    min_pos_gates: int = 32,
) -> dict[str, Any]:
    """Synthesize a protected rank-1 patch ``Delta W_up = u v^T`` for a SwiGLU block.

    Parameters
    ----------
    h_pos, h_neg, h_bg:
        Residual states entering the MLP block (shape ``(N, d)``). ``h_pos`` triggers
        the edit; ``h_neg`` and optional ``h_bg`` (defaults to ``h_neg``) are suppressed.
    w_gate, w_up, w_down:
        Frozen SwiGLU block weights of shapes ``(m, d)``, ``(m, d)``, ``(d, m)``.
    target_dir:
        Desired residual-space steering direction (shape ``(d,)``). If ``None``,
        defaults to ``mean(h_neg) - mean(h_pos)`` (steering failing states back toward clean).
    post_attn_norm:
        Optional pre-MLP RMSNorm weight of shape ``(d,)``.
    alpha, target_norm:
        Desired projection magnitude ``alpha * target_norm`` along ``target_dir``.
        When ``target_norm`` is ``None``, automatically uses ``mean(||h_pos||_2)``.

    Returns
    -------
    dict containing ``delta_w`` (float32 ``(m, d)``), rank-1 factors ``u`` (``(m,)``),
    ``v`` (``(d,)``), ``delta_factors`` (``{"U": [u], "V": [v]}``), and diagnostics.
    """
    if w_gate is None or w_up is None or w_down is None:
        raise ValueError("w_gate, w_up, and w_down must be provided")
    hp = np.asarray(h_pos, dtype=np.float64)
    hn = np.asarray(h_neg, dtype=np.float64)
    if hp.ndim == 1:
        hp = hp[None, :]
    if hn.ndim == 1:
        hn = hn[None, :]
    hb = np.asarray(h_bg, dtype=np.float64) if h_bg is not None else hn
    if hb.ndim == 1:
        hb = hb[None, :]

    if post_attn_norm is not None:
        xp = rms_norm(hp, post_attn_norm, zero_centered=zero_centered_norm)
        xn = rms_norm(hn, post_attn_norm, zero_centered=zero_centered_norm)
        xb = rms_norm(hb, post_attn_norm, zero_centered=zero_centered_norm)
    else:
        xp, xn, xb = hp, hn, hb

    wg = np.asarray(w_gate, dtype=np.float64)
    wu = np.asarray(w_up, dtype=np.float64)
    wd = np.asarray(w_down, dtype=np.float64)

    if target_dir is None:
        t_vec = np.mean(hn, axis=0) - np.mean(hp, axis=0)
    else:
        t_vec = np.asarray(target_dir, dtype=np.float64).reshape(-1)
    t_norm = float(np.linalg.norm(t_vec))
    if t_norm <= 1e-12:
        raise ValueError("target_dir must be nonzero")
    t_unit = t_vec / t_norm

    eff_target_norm = float(np.mean(np.linalg.norm(hp, axis=-1))) if target_norm is None else float(target_norm)

    # 1. Weighted dual ridge discriminant in R^d: pos = 1, neg = 0, bg = 0.
    x_all = np.concatenate([xp, xn, xb], axis=0)
    n_p, n_n, n_b = len(xp), len(xn), len(xb)
    y_all = np.concatenate([np.ones(n_p), np.zeros(n_n), np.zeros(n_b)])
    sample_w = np.concatenate([
        np.ones(n_p),
        np.full(n_n, float(neg_weight)),
        np.full(n_b, float(neg_weight)),
    ])
    sqrt_w = np.sqrt(sample_w)
    xw = x_all * sqrt_w[:, None]
    yw = y_all * sqrt_w

    gram_x = xw @ xw.T
    lam_x = float(gate_ridge_frac) * (float(np.trace(gram_x)) / max(1, len(yw))) + 1e-6
    dual_c = np.linalg.solve(gram_x + lam_x * np.eye(len(yw), dtype=np.float64), yw)
    v_res = xw.T @ dual_c

    denom_v = float(np.mean(xp @ v_res) - np.mean(xn @ v_res))
    if denom_v <= 1e-8:
        v_res = np.mean(xp, axis=0) - 0.5 * (np.mean(xn, axis=0) + np.mean(xb, axis=0))
        denom_v = float(np.mean(xp @ v_res) - np.mean(xn @ v_res))
    v_res = v_res / max(denom_v, 1e-8)

    # 2. Protected output vector u in R^m via weighted minimum-norm ridge solve on A = W_down @ diag(a_lin).
    # Purely linear/polynomial static algebra (zero elementwise nonlinearities like `>` or `abs`):
    # SiLU(z) = z * sigmoid(z) has the exact same sign as z everywhere, so the first-order slope
    # a_lin = pos_gate_slope * mean(X_pos @ W_gate^T) preserves sign on every neuron without thresholding.
    x_pos_mean = np.mean(xp, axis=0)
    gl_mean = x_pos_mean @ wg.T
    gb = xb @ wg.T
    ub = xb @ wu.T
    gl_rms = float(np.sqrt(np.mean(gl_mean * gl_mean)))
    if gl_rms <= 1e-8:
        a_lin = np.ones_like(gl_mean, dtype=np.float64)
    else:
        a_lin = float(pos_gate_slope) * gl_mean

    lin_bg = np.sqrt(np.mean((ub * ub) * (gb * gb), axis=0) + 1e-12)
    scale_bg = float(np.mean(lin_bg)) + 1e-8
    d_safe = 1.0 / (1.0 + float(bg_protect_strength) * (lin_bg / scale_bg))

    a_mat = wd * a_lin[None, :]
    gram_out = (a_mat * d_safe[None, :]) @ a_mat.T
    mu_out = float(out_ridge_frac) * (float(np.trace(gram_out)) / max(1, gram_out.shape[0])) + 1e-6
    u_dir = d_safe * (
        a_mat.T @ np.linalg.solve(gram_out + mu_out * np.eye(gram_out.shape[0], dtype=np.float64), t_unit)
    )

    pred_proj = float((a_mat @ u_dir) @ t_unit)
    if pred_proj <= 1e-8:
        u_dir = a_lin * (wd.T @ t_unit)
        pred_proj = float((a_mat @ u_dir) @ t_unit)

    u_write = u_dir * ((float(alpha) * eff_target_norm) / max(pred_proj, 1e-8))
    dw = np.outer(u_write, v_res).astype(np.float32)
    u_f32 = u_write.astype(np.float32)
    v_f32 = v_res.astype(np.float32)

    return {
        "delta_w": dw,
        "u": u_f32,
        "v": v_f32,
        "diagnostics": {
            "pos_discriminant_mean": float(np.mean(xp @ v_res)),
            "neg_discriminant_mean": float(np.mean(xn @ v_res)),
            "bg_discriminant_mean": float(np.mean(xb @ v_res)),
            "active_pos_gates": int(len(gl_mean)),
            "target_norm_used": eff_target_norm,
            "delta_frobenius_norm": float(np.linalg.norm(dw)),
        },
    }


def rank1_steering_from_states(
    h_pos: np.ndarray,
    h_neg: np.ndarray,
    layer_weights: dict[str, np.ndarray],
    target_dir: np.ndarray | None = None,
    h_bg: np.ndarray | None = None,
    alpha: float = 0.90,
    zero_centered_norm: bool = False,
    **kwargs: Any,
) -> dict[str, Any]:
    """Ergonomic 3-argument wrapper around :func:`residual_rank1_edit`.

    Accepts ``layer_weights = {"gate": W_gate, "up": W_up, "down": W_down, "norm": W_norm}``
    (``"norm"`` optional), auto-scales ``target_norm`` to ``mean(||h_pos||_2)``, and
    defaults ``target_dir`` to ``mean(h_neg) - mean(h_pos)`` when omitted.
    """
    return residual_rank1_edit(
        h_pos=h_pos,
        h_neg=h_neg,
        h_bg=h_bg,
        w_gate=layer_weights["gate"],
        w_up=layer_weights["up"],
        w_down=layer_weights["down"],
        target_dir=target_dir,
        post_attn_norm=layer_weights.get("norm"),
        zero_centered_norm=zero_centered_norm,
        alpha=alpha,
        **kwargs,
    )


def rank_layers_by_contrast(
    layer_states: dict[int, tuple[np.ndarray, ...]],
    layer_weights: dict[int, dict[str, np.ndarray]] | None = None,
    zero_centered_norm: bool = False,
) -> list[dict[str, Any]]:
    """Rank candidate layers from highest to lowest target-vs-clean residual contrast.

    ``layer_states`` maps ``layer_idx -> (h_pos, h_neg)`` or ``(h_pos, h_neg, h_bg)``.
    Returns a sorted list of dicts with ``layer``, ``residual_separation``, and (when
    ``layer_weights`` is supplied) ``top_safe_contrast_sum``.
    """
    rows: list[dict[str, Any]] = []
    for layer_idx, states in layer_states.items():
        hp = states[0]
        hn = states[1]
        hb = states[2] if len(states) > 2 else None
        lw = layer_weights.get(layer_idx) if layer_weights is not None else None
        prof = contrast_residual_profile(
            hp,
            hn,
            h_bg=hb,
            w_gate=lw["gate"] if lw is not None else None,
            w_up=lw["up"] if lw is not None else None,
            w_down=lw["down"] if lw is not None else None,
            post_attn_norm=lw.get("norm") if lw is not None else None,
            zero_centered_norm=zero_centered_norm,
        )
        rows.append({
            "layer": int(layer_idx),
            "residual_separation": float(prof["residual_separation"]),
            "pos_mean_norm": float(prof["pos_mean_norm"]),
            "top_safe_contrast_sum": float(prof.get("top_safe_contrast_sum", 0.0)),
        })
    rows.sort(key=lambda r: (r["residual_separation"], r["top_safe_contrast_sum"]), reverse=True)
    return rows
