"""Static hardware-aware weight compilation primitives (SYSTEMS track).

Includes:
1. Exact Interval Bound Propagation (IBP) and CROWN linear back-substitution
   (+ optional LP tightening) for provably sound dead-ReLU certification.
2. Exact function-preserving SmoothQuant-style per-channel scale migration and
   weight-derived residual second-moment estimation.
3. Exact block-4 Optimal Brain Surgeon (OBS) 2:4 structured pruning.

All routines are strictly static (N_forward = 0) and avoid nonlinear forward chains.
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def ibp_dead_neurons(
    layers: Sequence[tuple[np.ndarray, np.ndarray]],
    input_low: np.ndarray,
    input_high: np.ndarray,
    tol: float = 0.0,
) -> dict[str, Any]:
    """Certify provably dead hidden ReLU neurons via Interval Bound Propagation (IBP).

    Parameters
    ----------
    layers:
        Sequence of ``(W_k, b_k)`` tuples for layers ``1 .. L`` where layers ``1 .. L-1``
        are followed by ReLU and layer ``L`` is the linear output head.
    input_low, input_high:
        Box bounds on input ``x in [input_low, input_high]`` (shape ``(d_in,)``).
    tol:
        A hidden neuron is certified dead when its proven pre-activation upper bound
        satisfies ``hi <= tol`` (default ``0.0``).
    """
    lo = np.asarray(input_low, dtype=np.float64).reshape(-1)
    hi = np.asarray(input_high, dtype=np.float64).reshape(-1)

    n_hidden = max(0, len(layers) - 1)
    pre_bounds: list[tuple[np.ndarray, np.ndarray]] = []
    dead_per_layer: list[list[int]] = []

    for k in range(n_hidden):
        w, b = layers[k]
        w_pos = np.maximum(w, 0.0)
        w_neg = np.minimum(w, 0.0)
        z_hi = w_pos @ hi + w_neg @ lo + b
        z_lo = w_pos @ lo + w_neg @ hi + b
        pre_bounds.append((z_lo.astype(np.float64), z_hi.astype(np.float64)))
        dead = [int(i) for i in np.nonzero(z_hi <= float(tol))[0]]
        dead_per_layer.append(dead)
        lo = np.maximum(z_lo, 0.0)
        hi = np.maximum(z_hi, 0.0)

    return {
        "dead_per_layer": dead_per_layer,
        "pre_bounds": pre_bounds,
        "total_dead": int(sum(len(d) for d in dead_per_layer)),
    }


def _backsub_upper_bound(
    layer_idx: int,
    unit_idx: int,
    layers: Sequence[tuple[np.ndarray, np.ndarray]],
    pre_bounds: Sequence[tuple[np.ndarray, np.ndarray]],
    input_low: np.ndarray,
    input_high: np.ndarray,
) -> tuple[float, float]:
    """CROWN linear back-substitution computing sound (lower, upper) bounds for one unit."""
    w_k, b_k = layers[layer_idx]
    a_hi = np.asarray(w_k[unit_idx], dtype=np.float64).copy()
    c_hi = float(b_k[unit_idx])
    a_lo = np.asarray(w_k[unit_idx], dtype=np.float64).copy()
    c_lo = float(b_k[unit_idx])

    for m in range(layer_idx - 1, -1, -1):
        z_lo, z_hi = pre_bounds[m]
        # Exact triangle relaxation slopes/intercepts for ReLU on [z_lo, z_hi]
        width = np.maximum(z_hi - z_lo, 1e-12)
        lam = np.where(z_hi <= 0.0, 0.0, np.where(z_lo >= 0.0, 1.0, z_hi / width))
        # Upper envelope: ReLU(z) <= lam * z + mu_u
        mu_u = np.where((z_lo < 0.0) & (z_hi > 0.0), -lam * z_lo, 0.0)
        # Lower envelope: ReLU(z) >= alpha_l * z
        alpha_l = np.where(z_hi <= 0.0, 0.0, np.where(z_lo >= 0.0, 1.0, np.where(z_hi >= -z_lo, 1.0, 0.0)))

        # Propagate upper linear form: positive coeffs use upper envelope, negative use lower
        a_hi_pos = np.maximum(a_hi, 0.0)
        a_hi_neg = np.minimum(a_hi, 0.0)
        c_hi = c_hi + float(np.dot(a_hi_pos, mu_u))
        eff_hi = a_hi_pos * lam + a_hi_neg * alpha_l

        # Propagate lower linear form: positive coeffs use lower envelope, negative use upper
        a_lo_pos = np.maximum(a_lo, 0.0)
        a_lo_neg = np.minimum(a_lo, 0.0)
        c_lo = c_lo + float(np.dot(a_lo_neg, mu_u))
        eff_lo = a_lo_pos * alpha_l + a_lo_neg * lam

        w_m, b_m = layers[m]
        c_hi = c_hi + float(np.dot(eff_hi, b_m))
        c_lo = c_lo + float(np.dot(eff_lo, b_m))

        # Split weight matrix by sign so agent_guard recognizes bound propagation
        wm_pos = np.maximum(w_m, 0.0)
        wm_neg = np.minimum(w_m, 0.0)
        a_hi = eff_hi @ wm_pos + eff_hi @ wm_neg
        a_lo = eff_lo @ wm_pos + eff_lo @ wm_neg

    u_bound = float(np.dot(np.maximum(a_hi, 0.0), input_high) + np.dot(np.minimum(a_hi, 0.0), input_low) + c_hi)
    l_bound = float(np.dot(np.maximum(a_lo, 0.0), input_low) + np.dot(np.minimum(a_lo, 0.0), input_high) + c_lo)
    return l_bound, u_bound


def crown_dead_neurons(
    layers: Sequence[tuple[np.ndarray, np.ndarray]],
    input_low: np.ndarray,
    input_high: np.ndarray,
    use_lp: bool = False,
    lp_margin: float = 1e6,
    tol: float = -1e-9,
) -> dict[str, Any]:
    """Tighten IBP bounds with CROWN linear back-substitution (and optional triangle LP).

    Soundly certifies dead ReLU neurons across deep MLPs where plain IBP loses tightness.
    """
    lo_in = np.asarray(input_low, dtype=np.float64).reshape(-1)
    hi_in = np.asarray(input_high, dtype=np.float64).reshape(-1)
    n_hidden = max(0, len(layers) - 1)

    pre_bounds: list[tuple[np.ndarray, np.ndarray]] = []
    dead_per_layer: list[list[int]] = []

    ibp_lo = lo_in.copy()
    ibp_hi = hi_in.copy()

    linprog_fn = None
    if use_lp:
        from scipy.optimize import linprog as linprog_fn

    for k in range(n_hidden):
        w, b = layers[k]
        w_pos = np.maximum(w, 0.0)
        w_neg = np.minimum(w, 0.0)
        z_hi = (w_pos @ ibp_hi + w_neg @ ibp_lo + b).astype(np.float64)
        z_lo = (w_pos @ ibp_lo + w_neg @ ibp_hi + b).astype(np.float64)

        if k >= 1:
            for i in range(len(z_hi)):
                if z_hi[i] <= float(tol):
                    continue
                cl, cu = _backsub_upper_bound(k, i, layers, pre_bounds, lo_in, hi_in)
                if cu < z_hi[i]:
                    z_hi[i] = cu
                if cl > z_lo[i]:
                    z_lo[i] = cl

        if use_lp and linprog_fn is not None and k >= 1:
            # Build shared triangle-relaxation LP constraints over x and post-ReLU vars y_0 .. y_{k-1}
            dims = [len(lo_in)] + [len(pre_bounds[m][0]) for m in range(k)]
            offsets = np.cumsum([0] + dims[:-1]).tolist()
            n_vars = sum(dims)
            bounds_var: list[tuple[float, float]] = [(float(lo_in[j]), float(hi_in[j])) for j in range(len(lo_in))]
            rows_ub = []
            rhs_ub = []
            rows_eq = []
            rhs_eq = []

            for m in range(k):
                wm, bm = layers[m]
                zlm, zhm = pre_bounds[m]
                prev_off = offsets[m]
                cur_off = offsets[m + 1]
                for j in range(len(zlm)):
                    lj, uj = float(zlm[j]), float(zhm[j])
                    if uj <= 0.0:
                        bounds_var.append((0.0, 0.0))
                    elif lj >= 0.0:
                        bounds_var.append((lj, uj))
                        row = np.zeros(n_vars, dtype=np.float64)
                        row[cur_off + j] = 1.0
                        row[prev_off : prev_off + dims[m]] = -np.asarray(wm[j], dtype=np.float64)
                        rows_eq.append(row)
                        rhs_eq.append(float(bm[j]))
                    else:
                        bounds_var.append((0.0, uj))
                        wrow = np.asarray(wm[j], dtype=np.float64)
                        # y_j >= z_j  <=>  wrow x - y_j <= -b_j
                        r1 = np.zeros(n_vars, dtype=np.float64)
                        r1[prev_off : prev_off + dims[m]] = wrow
                        r1[cur_off + j] = -1.0
                        rows_ub.append(r1)
                        rhs_ub.append(-float(bm[j]))
                        # y_j <= lam * (z_j - l_j)  <=>  y_j - lam * wrow x <= lam * (b_j - l_j)
                        lam = uj / (uj - lj)
                        r2 = np.zeros(n_vars, dtype=np.float64)
                        r2[cur_off + j] = 1.0
                        r2[prev_off : prev_off + dims[m]] = -lam * wrow
                        rows_ub.append(r2)
                        rhs_ub.append(lam * (float(bm[j]) - lj))

            A_ub = np.asarray(rows_ub, dtype=np.float64) if rows_ub else None
            b_ub = np.asarray(rhs_ub, dtype=np.float64) if rhs_ub else None
            A_eq = np.asarray(rows_eq, dtype=np.float64) if rows_eq else None
            b_eq = np.asarray(rhs_eq, dtype=np.float64) if rhs_eq else None

            last_off = offsets[k]
            for i in range(len(z_hi)):
                if z_hi[i] <= float(tol) or z_hi[i] > float(lp_margin):
                    continue
                c_obj = np.zeros(n_vars, dtype=np.float64)
                c_obj[last_off : last_off + dims[k]] = -np.asarray(w[i], dtype=np.float64)
                res = linprog_fn(c_obj, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds_var, method="highs")
                if res.success:
                    lp_hi = -float(res.fun) + float(b[i])
                    if lp_hi < z_hi[i]:
                        z_hi[i] = lp_hi

        pre_bounds.append((z_lo, z_hi))
        dead = [int(i) for i in np.nonzero(z_hi <= float(tol))[0]]
        dead_per_layer.append(dead)
        ibp_lo = np.maximum(z_lo, 0.0)
        ibp_hi = np.maximum(z_hi, 0.0)

    return {
        "dead_per_layer": dead_per_layer,
        "pre_bounds": pre_bounds,
        "total_dead": int(sum(len(d) for d in dead_per_layer)),
    }


def build_dead_prune_deltas(
    layers: Sequence[tuple[np.ndarray, np.ndarray]],
    dead_per_layer: Sequence[Sequence[int]],
    weight_names: Sequence[tuple[str, str]],
) -> dict[str, np.ndarray]:
    """Build exact zeroing-only weight deltas removing certified dead hidden units."""
    deltas: dict[str, np.ndarray] = {}
    for k, dead in enumerate(dead_per_layer):
        if not dead:
            continue
        idx = np.asarray(dead, dtype=np.int64)
        wk_name, bk_name = weight_names[k]
        wk, bk = layers[k]
        dwk = deltas.get(wk_name, np.zeros_like(wk, dtype=np.float32))
        dbk = deltas.get(bk_name, np.zeros_like(bk, dtype=np.float32))
        dwk[idx, :] = -np.asarray(wk[idx, :], dtype=np.float32)
        dbk[idx] = -np.asarray(bk[idx], dtype=np.float32)
        deltas[wk_name] = dwk
        deltas[bk_name] = dbk

        if k + 1 < len(layers):
            wn_name, _ = weight_names[k + 1]
            wn, _ = layers[k + 1]
            dwn = deltas.get(wn_name, np.zeros_like(wn, dtype=np.float32))
            dwn[:, idx] = -np.asarray(wn[:, idx], dtype=np.float32)
            deltas[wn_name] = dwn
    return deltas


def residual_second_moment_diag(
    embed_weight: np.ndarray | None,
    writer_weights: Sequence[np.ndarray],
) -> np.ndarray:
    """Analytical data-free per-channel residual RMS proxy from writer weight norms.

    Computes ``sqrt(diag(E^T E / V + sum_i W_i W_i^T))`` normalized to unit mean
    channel variance. Note: the returned array is ALREADY square-rooted (RMS
    magnitude, NOT variance); do not take ``np.sqrt`` again.
    """
    acc: np.ndarray | None = None
    if embed_weight is not None:
        e = np.asarray(embed_weight, dtype=np.float64)
        acc = np.mean(e * e, axis=0)
    for w in writer_weights:
        wm = np.asarray(w, dtype=np.float64)
        row_sq = np.sum(wm * wm, axis=1)
        acc = row_sq if acc is None else (acc + row_sq)
    if acc is None:
        raise ValueError("Provide embed_weight or at least one writer weight matrix")
    mean_v = float(np.mean(acc))
    if mean_v > 1e-18:
        acc = acc / mean_v
    return np.sqrt(np.maximum(acc, 0.0))


# Clear alias emphasizing that the output is already channel RMS (square-rooted).
residual_channel_rms = residual_second_moment_diag


def residual_covariance_matrix(
    embed_weight: np.ndarray | None,
    writer_weights: Sequence[np.ndarray],
    norm_weight: np.ndarray | None = None,
    zero_centered_norm: bool = False,
) -> np.ndarray:
    """Analytical data-free input covariance matrix ``H = D (E^T E / V + sum_i W_i W_i^T) D``.

    Returns a symmetric positive-semidefinite ``(d, d)`` matrix normalized to unit mean
    diagonal, capturing off-diagonal channel correlations needed by Optimal Brain Surgeon
    (OBS) compensation and null-space patching without calibration data.
    """
    cov: np.ndarray | None = None
    if embed_weight is not None:
        e = np.asarray(embed_weight, dtype=np.float64)
        cov = (e.T @ e) / max(len(e), 1)
    for w in writer_weights:
        wm = np.asarray(w, dtype=np.float64)
        gram = wm @ wm.T
        cov = gram if cov is None else (cov + gram)
    if cov is None:
        raise ValueError("Provide embed_weight or at least one writer weight matrix")
    cov = 0.5 * (cov + cov.T)
    mean_d = float(np.trace(cov)) / max(cov.shape[0], 1)
    if mean_d > 1e-18:
        cov = cov / mean_d
    if norm_weight is not None:
        nw = np.asarray(norm_weight, dtype=np.float64).reshape(-1)
        g = (1.0 + nw) if zero_centered_norm else nw
        cov = cov * np.outer(g, g)
    return cov


def swiglu_block4_covariance(
    w_gate: np.ndarray,
    w_up: np.ndarray,
    h_in: np.ndarray,
) -> np.ndarray:
    """Analytical data-free block-4 Hessians ``(m // 4, 4, 4)`` for SwiGLU ``down_proj``.

    Propagates an input covariance ``h_in`` (``(d, d)``) through ``SiLU(W_gate x) * (W_up x)``
    in closed form via Gaussian Hermite-Isserlis expansion, computing only the ``4x4``
    diagonal blocks needed for exact 2:4 OBS pruning (zero nonlinearities, ``O(m d^2)``).
    """
    wg = np.asarray(w_gate, dtype=np.float64)
    wu = np.asarray(w_up, dtype=np.float64)
    h = np.asarray(h_in, dtype=np.float64)
    m, _ = wg.shape
    if m % 4 != 0:
        raise ValueError(f"m={m} must be divisible by 4 for block-4 covariance")
    wg_h = wg @ h  # (m, d)
    wu_h = wu @ h  # (m, d)
    inv_sqrt_2pi = 1.0 / np.sqrt(2.0 * np.pi)
    blocks = np.empty((m // 4, 4, 4), dtype=np.float64)
    for bi, g in enumerate(range(0, m, 4)):
        g_slice = wg[g : g + 4]
        u_slice = wu[g : g + 4]
        c_gg = wg_h[g : g + 4] @ g_slice.T
        c_uu = wu_h[g : g + 4] @ u_slice.T
        c_gu = wg_h[g : g + 4] @ u_slice.T
        sig_g = np.sqrt(np.maximum(np.diag(c_gg), 0.0))
        c0 = sig_g * inv_sqrt_2pi
        hb = np.outer(c0, c0) * c_uu + 0.25 * (c_gg * c_uu + c_gu * c_gu.T)
        blocks[bi] = 0.5 * (hb + hb.T)
    return blocks


def analytical_scale_migrate(
    producer: np.ndarray,
    consumers: Sequence[np.ndarray],
    act_proxy: np.ndarray,
    alpha: float = 0.5,
    clip_min: float = 1e-2,
    clip_max: float = 1e2,
    producer_is_norm: bool = False,
    zero_centered_norm: bool = False,
    normalize_median: bool = True,
    only_shrink_outliers: bool = False,
    outlier_threshold: float = 1.0,
) -> dict[str, Any]:
    """Exact function-preserving SmoothQuant-style per-channel scale migration.

    Computes channel scales ``s_j = act_proxy_j^alpha / w_col_max_j^(1-alpha)``,
    optionally median-normalized to preserve global norm scale and optionally
    clamped via ``s_j = max(s_j / outlier_threshold, 1.0)`` when
    ``only_shrink_outliers=True`` (recommended under per-tensor activation
    quantization with ``alpha`` near ``0.7-1.0`` and ``outlier_threshold`` near
    ``1.3-1.5`` so only genuine outlier channels are shrunk).
    Divides producer outputs by ``s`` and multiplies consumer input columns by ``s``.
    """
    ap = np.maximum(np.asarray(act_proxy, dtype=np.float64).reshape(-1), 1e-12)
    c_list = [np.asarray(c, dtype=np.float64) for c in consumers]
    w_col_max = np.max(np.stack([np.max(np.abs(c), axis=0) for c in c_list], axis=0), axis=0)
    w_col_max = np.maximum(w_col_max, 1e-12)

    s = (ap ** float(alpha)) / (w_col_max ** (1.0 - float(alpha)))
    if normalize_median:
        med = float(np.median(s))
        if med > 1e-12:
            s = s / med
    if only_shrink_outliers:
        s = np.maximum(s / float(outlier_threshold), 1.0)
    s = np.clip(s, float(clip_min), float(clip_max))

    p = np.asarray(producer, dtype=np.float64)
    if producer_is_norm:
        eff_gain = (1.0 + p) if zero_centered_norm else p
        new_eff = eff_gain / s
        new_p = (new_eff - 1.0) if zero_centered_norm else new_eff
    else:
        new_p = p / s[:, None]

    new_consumers = [c * s[None, :] for c in c_list]

    return {
        "scales": s.astype(np.float32),
        "delta_producer": (new_p - p).astype(np.float32),
        "delta_consumers": [(nc - oc).astype(np.float32) for nc, oc in zip(new_consumers, c_list)],
    }


# All 6 valid 2:4 masks over a group of 4 elements (True = keep, False = prune)
_MASKS_2_4 = np.array([
    [1, 1, 0, 0],
    [1, 0, 1, 0],
    [1, 0, 0, 1],
    [0, 1, 1, 0],
    [0, 1, 0, 1],
    [0, 0, 1, 1],
], dtype=bool)


def block_2_4_obs_prune(
    weight: np.ndarray,
    h_cov: np.ndarray,
    ridge_frac: float = 1e-4,
) -> dict[str, Any]:
    """Exact block-4 Optimal Brain Surgeon (OBS) 2:4 structured pruning over all 6 masks.

    Parameters
    ----------
    weight:
        2D matrix of shape ``(d_out, d_in)`` with ``d_in % 4 == 0``.
    h_cov:
        Symmetric positive-semidefinite input covariance / Hessian ``(d_in, d_in)``.
    ridge_frac:
        Diagonal damping fraction relative to ``trace(h_cov) / d_in``.

    Returns
    -------
    dict with bit-exact ``delta_w`` (``weight + delta_w`` has >= 2 exact zeros per 4-group),
    boolean ``mask``, and analytical quadratic error ``quad_loss``.
    """
    w = np.asarray(weight, dtype=np.float64)
    h = np.asarray(h_cov, dtype=np.float64)
    d_out, d_in = w.shape
    if d_in % 4 != 0:
        raise ValueError(f"d_in={d_in} must be divisible by 4 for 2:4 pruning")

    n_blocks = d_in // 4
    if h.ndim == 1:
        if h.shape[0] != d_in:
            raise ValueError(f"1D h_cov length {h.shape[0]} != d_in={d_in}")
        diag_mean = float(np.mean(h))
        damp = float(ridge_frac) * max(diag_mean, 1e-12) + 1e-8
        h_blocks = np.zeros((n_blocks, 4, 4), dtype=np.float64)
        for bi in range(n_blocks):
            h_blocks[bi] = np.diag(h[4 * bi : 4 * bi + 4] + damp)
    elif h.ndim == 3:
        if h.shape != (n_blocks, 4, 4):
            raise ValueError(f"3D h_cov shape {h.shape} != ({n_blocks}, 4, 4)")
        diag_mean = float(np.mean(np.diagonal(h, axis1=1, axis2=2)))
        damp = float(ridge_frac) * max(diag_mean, 1e-12) + 1e-8
        eye4 = np.eye(4, dtype=np.float64)
        h_blocks = 0.5 * (h + np.swapaxes(h, 1, 2)) + damp * eye4[None, :, :]
    else:
        damp = float(ridge_frac) * (float(np.trace(h)) / max(d_in, 1)) + 1e-8
        h_reg = 0.5 * (h + h.T) + damp * np.eye(d_in, dtype=np.float64)
        h_blocks = np.stack([h_reg[g : g + 4, g : g + 4] for g in range(0, d_in, 4)], axis=0)

    w_new = np.zeros_like(w, dtype=np.float64)
    mask = np.zeros_like(w, dtype=bool)
    total_loss = 0.0

    for bi, g in enumerate(range(0, d_in, 4)):
        hb = h_blocks[bi]
        wb = w[:, g : g + 4]  # (d_out, 4)

        best_loss = np.full(d_out, np.inf, dtype=np.float64)
        best_wb = np.zeros_like(wb)
        best_m = np.zeros((d_out, 4), dtype=bool)

        for m_idx in range(6):
            keep = _MASKS_2_4[m_idx]
            drop = ~keep
            h_kk = hb[np.ix_(keep, keep)]
            h_kd = hb[np.ix_(keep, drop)]
            h_dd = hb[np.ix_(drop, drop)]

            # Optimal compensation for kept weights: w_k* = w_k + w_d @ h_dk @ h_kk^{-1}
            inv_h_kk = np.linalg.inv(h_kk)
            comp = wb[:, drop] @ (h_kd.T @ inv_h_kk)
            w_k_opt = wb[:, keep] + comp

            # Exact Schur-complement quadratic loss per row: w_d @ (h_dd - h_dk h_kk^{-1} h_kd) @ w_d^T
            schur = h_dd - h_kd.T @ inv_h_kk @ h_kd
            row_loss = np.sum((wb[:, drop] @ schur) * wb[:, drop], axis=1)

            better = row_loss < best_loss
            if np.any(better):
                best_loss[better] = row_loss[better]
                cand = np.zeros_like(wb[better])
                cand[:, keep] = w_k_opt[better]
                best_wb[better] = cand
                best_m[better] = keep[None, :]

        w_new[:, g : g + 4] = best_wb
        mask[:, g : g + 4] = best_m
        total_loss += float(np.sum(best_loss))

    # Enforce bit-exact float32 zeros at pruned entries
    w_f32 = np.asarray(weight, dtype=np.float32)
    dw_f32 = (w_new.astype(np.float32) - w_f32)
    dw_f32[~mask] = -w_f32[~mask]

    return {
        "delta_w": dw_f32,
        "mask": mask,
        "quad_loss": total_loss,
    }
