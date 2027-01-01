"""Shared file-backed tool operations powering both the `wsp` CLI and MCP server.

Every operation accepts file paths and small scalar arguments, executes strictly
through `wsp_toolkit`'s audited NumPy/SciPy primitives, writes any output `.npz`
artifact to disk, and returns a compact JSON-serializable summary. Zero task IDs,
zero benchmark prompts, and zero hardcoded model/layer assumptions exist here.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .forensics import (
    delta_svd_forensics,
    gram_spectral_profile,
    ov_qk_composition_matrix,
    rope_positional_kernel,
)
from .hardware_ops import (
    analytical_scale_migrate,
    block_2_4_obs_prune,
    build_dead_prune_deltas,
    crown_dead_neurons,
    ibp_dead_neurons,
    residual_channel_rms,
    residual_covariance_matrix,
    swiglu_block4_covariance,
)
from .io_ops import (
    dominant_layer_prefix,
    list_weight_shapes,
    load_layered_states,
    load_state_matrix,
    load_weight_tensors,
    resolve_swiglu_layer_keys,
    resolve_token_id_from_text,
    resolve_token_unembedding,
    save_delta_npz,
)
from .linear_patch import attention_head_patch
from .rank1_steer import rank1_steering_from_states, rank_layers_by_contrast
from .verify_ops import check_scale_migration, inspect_delta_patch


def tool_inspect_weights(
    weights_path: str,
    contains: str | None = None,
    limit: int = 64,
) -> dict[str, Any]:
    """Inspect parameter names, shapes, dtypes, and config summary of a checkpoint."""
    return list_weight_shapes(weights_path, contains=contains, limit=limit)


def _extract_attention_layers(
    weights_path: str,
    head_dim: int | None = None,
) -> tuple[list[int], list[np.ndarray], list[np.ndarray], list[np.ndarray], list[np.ndarray]]:
    """Auto-detect per-layer attention (W_Q, W_K, W_V, W_O) tensors in 3-D per-head layout."""
    idx = list_weight_shapes(weights_path, limit=10_000)
    names = [t["name"] for t in idx["tensors"]]
    cfg = idx.get("config") or {}

    # Pattern A: 3-D per-head arrays such as blocks.{l}.attn.W_Q -> (H, d_head, d_model)
    re_3d = re.compile(r"(?:^|[._])(?:blocks|layers)\.(\d+)\..*W_(Q|K|V|O)$")
    found_3d: dict[int, dict[str, str]] = {}
    for n in names:
        m = re_3d.search(n)
        if m:
            found_3d.setdefault(int(m.group(1)), {})[m.group(2)] = n

    if found_3d:
        layer_ids = sorted(l for l, d in found_3d.items() if "Q" in d and "K" in d)
        req_keys = [k for l in layer_ids for k in found_3d[l].values()]
        tensors = load_weight_tensors(weights_path, req_keys)
        wq_l, wk_l, wv_l, wo_l = [], [], [], []
        for l in layer_ids:
            d = found_3d[l]
            wq_l.append(tensors[d["Q"]])
            wk_l.append(tensors[d["K"]])
            if "V" in d and "O" in d:
                wv_l.append(tensors[d["V"]])
                wo_l.append(tensors[d["O"]])
        return layer_ids, wq_l, wk_l, wv_l, wo_l

    # Pattern B: Standard 2-D Hugging Face self_attn.{q,k,v,o}_proj.weight
    re_hf = re.compile(r"layers\.(\d+)\.self_attn\.(q|k|v|o)_proj\.weight$")
    found_hf: dict[int, dict[str, str]] = {}
    for n in names:
        m = re_hf.search(n)
        if m:
            found_hf.setdefault(int(m.group(1)), {})[m.group(2)] = n

    if not found_hf:
        raise KeyError(
            "Could not auto-detect per-layer attention Q/K weights; inspect parameter names with wsp inspect."
        )

    layer_ids = sorted(l for l, d in found_hf.items() if "q" in d and "k" in d)
    req_keys = [k for l in layer_ids for k in found_hf[l].values()]
    tensors = load_weight_tensors(weights_path, req_keys)
    hd = int(head_dim or cfg.get("head_dim") or 0)
    if hd <= 0:
        n_h = int(cfg.get("num_attention_heads") or 0)
        q0 = tensors[found_hf[layer_ids[0]]["q"]]
        if n_h > 0 and q0.shape[0] % n_h == 0:
            hd = q0.shape[0] // n_h
        else:
            raise ValueError("Specify head_dim explicitly for 2-D attention weights without config.json.")

    wq_l, wk_l, wv_l, wo_l = [], [], [], []
    for l in layer_ids:
        d = found_hf[l]
        q = tensors[d["q"]]
        k = tensors[d["k"]]
        d_model = q.shape[1]
        n_q = q.shape[0] // hd
        n_k = k.shape[0] // hd
        q3 = q.reshape(n_q, hd, d_model)
        k3 = k.reshape(n_k, hd, d_model)
        if n_k != n_q and n_q % n_k == 0:
            k3 = np.repeat(k3, n_q // n_k, axis=0)
        wq_l.append(q3)
        wk_l.append(k3)
        if "v" in d and "o" in d:
            v = tensors[d["v"]]
            o = tensors[d["o"]]
            v3 = v.reshape(v.shape[0] // hd, hd, d_model)
            if v3.shape[0] != n_q and n_q % v3.shape[0] == 0:
                v3 = np.repeat(v3, n_q // v3.shape[0], axis=0)
            o3 = o.reshape(d_model, n_q, hd).transpose(1, 0, 2)
            wv_l.append(v3)
            wo_l.append(o3)
    return layer_ids, wq_l, wk_l, wv_l, wo_l


def tool_static_forensics(
    weights_path: str,
    mode: str,
    param: str | None = None,
    delta_path: str | None = None,
    max_delta: int = 16,
    base: float = 10000.0,
    rope_delta: float = 0.0,
    head_dim: int | None = None,
    top_k: int = 10,
) -> dict[str, Any]:
    """Run rotation- and permutation-invariant static weight forensics.

    Modes:
      - ``"rope"``: RoPE positional lag curves and previous-token margin per head.
      - ``"ov_qk"``: Cross-layer OV-to-QK K-composition and Q-composition pairs.
      - ``"gram"``: Gram eigenvalue spectrum & participation ratio on ``param``.
      - ``"svd"``: SVD effective rank and row/col outliers on ``delta_path`` or ``param``.
    """
    m = mode.strip().lower()
    if m == "rope":
        layer_ids, wq_l, wk_l, _, _ = _extract_attention_layers(weights_path, head_dim=head_dim)
        ranked: list[dict[str, Any]] = []
        for lay, wq, wk in zip(layer_ids, wq_l, wk_l):
            res = rope_positional_kernel(wq, wk, max_delta=max_delta, base=base)
            for h in range(len(res["peak_lag"])):
                k_row = res["kernels"][h]
                ranked.append({
                    "layer": int(lay),
                    "head": int(h),
                    "peak_lag": int(res["peak_lag"][h]),
                    "lag1_score": round(float(k_row[1]) if len(k_row) > 1 else 0.0, 5),
                    "lag0_score": round(float(k_row[0]), 5),
                    "prev_token_margin": round(float(res["prev_token_margin"][h]), 5),
                })
        ranked.sort(key=lambda r: r["prev_token_margin"], reverse=True)
        return {
            "mode": "rope",
            "n_layers": len(layer_ids),
            "n_heads_total": len(ranked),
            "top_by_prev_token_margin": ranked[: max(1, int(top_k))],
        }

    if m == "ov_qk":
        layer_ids, wq_l, wk_l, wv_l, wo_l = _extract_attention_layers(weights_path, head_dim=head_dim)
        if len(wv_l) != len(wq_l):
            raise ValueError("OV/QK composition requires W_V and W_O for every layer.")
        comp = ov_qk_composition_matrix(wq_l, wk_l, wv_l, wo_l, rope_delta=rope_delta, base=base)
        kt = comp["k_comp_trace"]
        kf = comp["k_comp_frob"]
        qf = comp["q_comp_frob"]
        n_l, n_h = kt.shape[0], kt.shape[1]
        pairs: list[dict[str, Any]] = []
        for l2 in range(1, n_l):
            for l1 in range(l2):
                for h2 in range(n_h):
                    for h1 in range(n_h):
                        pairs.append({
                            "src_layer": int(layer_ids[l1]),
                            "src_head": int(h1),
                            "dst_layer": int(layer_ids[l2]),
                            "dst_head": int(h2),
                            "k_comp_trace": round(float(kt[l2, h2, l1, h1]), 5),
                            "k_comp_frob": round(float(kf[l2, h2, l1, h1]), 5),
                            "q_comp_frob": round(float(qf[l2, h2, l1, h1]), 5),
                        })
        top_k_trace = sorted(pairs, key=lambda r: abs(r["k_comp_trace"]), reverse=True)[: max(1, int(top_k))]
        top_k_frob = sorted(pairs, key=lambda r: r["k_comp_frob"], reverse=True)[: max(1, int(top_k))]
        return {
            "mode": "ov_qk",
            "n_layers": n_l,
            "n_heads_per_layer": n_h,
            "top_k_comp_by_abs_trace": top_k_trace,
            "top_k_comp_by_frob": top_k_frob,
        }

    if m == "gram":
        if not param:
            raise ValueError("mode='gram' requires `param` (parameter name in weights_path).")
        mat = load_weight_tensors(weights_path, [param])[param]
        res = gram_spectral_profile(mat)
        return {
            "mode": "gram",
            "param": param,
            "shape": list(mat.shape),
            "energy": round(float(res["energy"]), 5),
            "participation_ratio": round(float(res["participation_ratio"]), 4),
            "entropy_rank": round(float(res["entropy_rank"]), 4),
            "stable_rank": round(float(res["stable_rank"]), 4),
            "bulk_median": round(float(res["bulk_median"]), 6),
            "excess_participation_ratio": round(float(res["excess_participation_ratio"]), 4),
            "top1_frac": round(float(res["top1_frac"]), 5),
            "top4_frac": round(float(res["top4_frac"]), 5),
            "top16_frac": round(float(res["top16_frac"]), 5),
        }

    if m == "svd":
        target_path = delta_path or weights_path
        if param:
            mat = load_weight_tensors(target_path, [param])[param]
            chosen = param
        else:
            idx = list_weight_shapes(target_path, limit=64)
            two_d = [t["name"] for t in idx["tensors"] if len(t["shape"]) == 2]
            if not two_d:
                raise ValueError(f"No 2-D matrix found in {target_path}.")
            chosen = two_d[0]
            mat = load_weight_tensors(target_path, [chosen])[chosen]
        res = delta_svd_forensics(mat, top_k=max(1, int(top_k)))
        return {
            "mode": "svd",
            "param": chosen,
            "shape": list(mat.shape),
            "frobenius_norm": round(float(res["frobenius_norm"]), 6),
            "effective_rank": round(float(res["effective_rank"]), 4),
            "energy_frac_top_k": round(float(res["energy_frac_top_k"]), 5),
            "singular_values_top_k": [round(float(x), 5) for x in res["singular_values_top_k"]],
            "top_row_indices": [int(i) for i in res["top_row_indices"]],
            "top_col_indices": [int(i) for i in res["top_col_indices"]],
        }

    raise ValueError(f"Unknown forensics mode {mode!r}; choose from 'rope', 'ov_qk', 'gram', 'svd'.")


def tool_rank_layers(
    pos_path: str | None = None,
    neg_path: str | None = None,
    bg_path: str | None = None,
    activations_path: str | None = None,
    pos_range: int = 1,
    neg_range: int = 0,
    weights_path: str | None = None,
    zero_centered_norm: bool = False,
) -> dict[str, Any]:
    """Rank probed layers by residual separation and linear SwiGLU contrast.

    Accepts either separate ``pos_path`` / ``neg_path`` files or a single
    combined ``activations_path`` (`wb.py probe activations -o act.json`) split
    by ``pos_range`` and ``neg_range``.
    """
    if activations_path:
        pos_map = load_layered_states(activations_path, range_idx=int(pos_range))
        neg_map = load_layered_states(activations_path, range_idx=int(neg_range))
    elif pos_path and neg_path:
        pos_map = load_layered_states(pos_path)
        neg_map = load_layered_states(neg_path)
    else:
        raise ValueError("Provide either `activations_path` or both `pos_path` and `neg_path`.")
    bg_map = load_layered_states(bg_path) if bg_path else {}
    common = sorted(set(pos_map.keys()) & set(neg_map.keys()))
    if not common:
        raise ValueError("No shared layers found between positive and negative states.")

    dom_pfx = dominant_layer_prefix(weights_path) if weights_path else ""
    layer_states: dict[int, tuple[Any, ...]] = {}
    layer_weights: dict[int, dict[str, np.ndarray]] | None = {} if weights_path else None
    for lay in common:
        if lay in bg_map:
            layer_states[lay] = (pos_map[lay], neg_map[lay], bg_map[lay])
        else:
            layer_states[lay] = (pos_map[lay], neg_map[lay])
        if weights_path and layer_weights is not None:
            keys = resolve_swiglu_layer_keys(weights_path, lay, prefix=dom_pfx)
            if all(r in keys for r in ("gate", "up", "down")):
                loaded = load_weight_tensors(weights_path, list(keys.values()))
                layer_weights[lay] = {r: loaded[k] for r, k in keys.items()}

    ranked = rank_layers_by_contrast(
        layer_states,
        layer_weights=layer_weights if layer_weights else None,
        zero_centered_norm=zero_centered_norm,
    )
    compact = []
    for r in ranked:
        row = {
            "layer": int(r["layer"]),
            "residual_separation": round(float(r["residual_separation"]), 4),
            "n_pos": int(len(pos_map[int(r["layer"])])),
            "n_neg": int(len(neg_map[int(r["layer"])])),
        }
        if "top_safe_contrast_sum" in r:
            row["top_safe_contrast_sum"] = round(float(r["top_safe_contrast_sum"]), 4)
        compact.append(row)
    return {
        "n_layers": len(compact),
        "best_layer": compact[0]["layer"] if compact else None,
        "ranked_layers": compact,
    }


def tool_rank1_residual_steer(
    weights_path: str,
    layer: int,
    out_path: str,
    pos_path: str | None = None,
    neg_path: str | None = None,
    activations_path: str | None = None,
    pos_range: int = 1,
    neg_range: int = 0,
    bg_path: str | None = None,
    target_token_id: int | None = None,
    target_text: str | None = None,
    target_dir_path: str | None = None,
    alpha: float = 0.90,
    zero_centered_norm: bool = False,
    factors_out_path: str | None = None,
    factors_json_path: str | None = None,
) -> dict[str, Any]:
    """Compute a background-protected rank-1 residual-reading MLP edit (`W_up`) and save `.npz`."""
    import json as _json

    if activations_path:
        h_pos = load_state_matrix(activations_path, layer=layer, range_idx=int(pos_range))
        h_neg = load_state_matrix(activations_path, layer=layer, range_idx=int(neg_range))
    elif pos_path and neg_path:
        h_pos = load_state_matrix(pos_path, layer=layer)
        h_neg = load_state_matrix(neg_path, layer=layer)
    else:
        raise ValueError("Provide either `activations_path` or both `pos_path` and `neg_path`.")
    if len(h_pos) == 0 or len(h_neg) == 0:
        raise ValueError(f"Empty positive ({len(h_pos)}) or negative ({len(h_neg)}) states at layer {layer}.")
    h_bg = load_state_matrix(bg_path, layer=layer) if bg_path else None

    dom_pfx = dominant_layer_prefix(weights_path)
    keys = resolve_swiglu_layer_keys(weights_path, layer, prefix=dom_pfx)
    for req in ("gate", "up", "down"):
        if req not in keys:
            raise KeyError(f"Layer {layer} missing SwiGLU projection {req!r} in {weights_path}.")
    loaded = load_weight_tensors(weights_path, list(keys.values()))
    lw = {r: loaded[k] for r, k in keys.items()}

    target_dir: np.ndarray | None = None
    target_source = "clean_state_return"
    if target_token_id is not None:
        target_dir = resolve_token_unembedding(weights_path, int(target_token_id))
        target_source = f"token_id:{int(target_token_id)}"
    elif target_text is not None:
        resolved_tid = resolve_token_id_from_text(weights_path, str(target_text))
        target_dir = resolve_token_unembedding(weights_path, resolved_tid)
        target_source = f"token_text:{target_text!r}->id:{resolved_tid}"
    elif target_dir_path is not None:
        td = load_state_matrix(target_dir_path)
        target_dir = td.mean(axis=0) if td.ndim == 2 else td.reshape(-1)
        target_source = f"file:{target_dir_path}"

    res = rank1_steering_from_states(
        h_pos=h_pos,
        h_neg=h_neg,
        layer_weights=lw,
        target_dir=target_dir,
        h_bg=h_bg,
        alpha=float(alpha),
        zero_centered_norm=bool(zero_centered_norm),
    )

    up_key = keys["up"]
    saved = save_delta_npz(out_path, {up_key: res["delta_w"]})
    if factors_out_path:
        save_delta_npz(factors_out_path, {"u": res["u"], "v": res["v"]})
    if factors_json_path:
        fp = Path(factors_json_path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(
            _json.dumps({
                up_key: {
                    "U": [np.asarray(res["u"], dtype=np.float32).tolist()],
                    "V": [np.asarray(res["v"], dtype=np.float32).tolist()],
                }
            })
        )

    diag = res["diagnostics"]
    return {
        "out_path": str(saved),
        "factors_out_path": str(factors_out_path) if factors_out_path else None,
        "factors_json_path": str(factors_json_path) if factors_json_path else None,
        "param_name": up_key,
        "shape": list(res["delta_w"].shape),
        "rank": 1,
        "alpha": float(alpha),
        "target_source": target_source,
        "n_pos": int(len(h_pos)),
        "n_neg": int(len(h_neg)),
        "n_bg": int(len(h_bg)) if h_bg is not None else 0,
        "pos_discriminant_mean": round(float(diag["pos_discriminant_mean"]), 4),
        "neg_discriminant_mean": round(float(diag["neg_discriminant_mean"]), 4),
        "bg_discriminant_mean": round(float(diag["bg_discriminant_mean"]), 4),
        "active_pos_gates": int(diag["active_pos_gates"]),
        "delta_frobenius_norm": round(float(diag["delta_frobenius_norm"]), 5),
    }


def tool_attention_head_patch(
    weights_path: str,
    param: str,
    heads: Sequence[int],
    n_heads: int,
    head_dim: int,
    out_path: str,
    scale_factors: Sequence[float] | None = None,
    mode: str = "o_proj",
    merge_existing: bool = False,
) -> dict[str, Any]:
    """Patch selected attention head slices and write (or merge into) a delta `.npz`."""
    w = load_weight_tensors(weights_path, [param])[param]
    delta = attention_head_patch(
        w,
        head_indices=[int(h) for h in heads],
        n_heads=int(n_heads),
        head_dim=int(head_dim),
        scale_factors=[float(s) for s in scale_factors] if scale_factors is not None else None,
        mode=mode,
    )
    payload: dict[str, np.ndarray] = {}
    out = Path(out_path)
    if merge_existing and out.is_file():
        with np.load(out, allow_pickle=False) as z:
            for k in z.files:
                payload[k] = z[k]
    payload[param] = delta
    saved = save_delta_npz(out, payload)
    return {
        "out_path": str(saved),
        "param_name": param,
        "heads": [int(h) for h in heads],
        "mode": mode,
        "shape": list(delta.shape),
        "nnz": int(np.count_nonzero(delta)),
        "frobenius_norm": round(float(np.linalg.norm(delta.astype(np.float64))), 6),
    }


def _detect_sequential_mlp_layers(weights_path: str) -> tuple[list[tuple[np.ndarray, np.ndarray]], list[tuple[str, str]]]:
    """Detect ordered `(W_k, b_k)` linear layers inside an MLP `.npz` checkpoint."""
    idx = list_weight_shapes(weights_path, limit=512)
    names = [t["name"] for t in idx["tensors"]]
    pairs: list[tuple[int, str, str]] = []
    # Match W1/b1, W_1/b_1, layers.0.weight/layers.0.bias, fc1.weight/fc1.bias
    for n in names:
        m = re.fullmatch(r"W_?(\d+)", n)
        if m:
            num = int(m.group(1))
            for bc in (f"b{num}", f"b_{num}"):
                if bc in names:
                    pairs.append((num, n, bc))
                    break
            continue
        m2 = re.fullmatch(r"(.+?)(\d+)\.weight", n)
        if m2:
            bname = f"{m2.group(1)}{m2.group(2)}.bias"
            if bname in names:
                pairs.append((int(m2.group(2)), n, bname))
    pairs.sort(key=lambda t: t[0])
    if len(pairs) < 2:
        raise ValueError(f"Could not detect >=2 sequential (W, b) layers in {weights_path}; keys={names[:16]}")
    req = [k for _, wk, bk in pairs for k in (wk, bk)]
    loaded = load_weight_tensors(weights_path, req)
    layers = [(loaded[wk], loaded[bk]) for _, wk, bk in pairs]
    wnames = [(wk, bk) for _, wk, bk in pairs]
    return layers, wnames


def tool_crown_dead_prune(
    weights_path: str,
    out_path: str,
    input_low: float = 0.0,
    input_high: float = 1.0,
    use_lp: bool = True,
    tol: float = -1e-9,
) -> dict[str, Any]:
    """Certify provably dead ReLU neurons via IBP + CROWN (+ optional LP) and save pruning delta."""
    layers, wnames = _detect_sequential_mlp_layers(weights_path)
    d_in = int(layers[0][0].shape[1])
    lo = np.full(d_in, float(input_low), dtype=np.float64)
    hi = np.full(d_in, float(input_high), dtype=np.float64)
    ibp_res = ibp_dead_neurons(layers, lo, hi, tol=0.0)
    crown_res = crown_dead_neurons(layers, lo, hi, use_lp=bool(use_lp), tol=float(tol))
    deltas = build_dead_prune_deltas(layers, crown_res["dead_per_layer"], wnames)
    saved = save_delta_npz(out_path, deltas)
    return {
        "out_path": str(saved),
        "n_hidden_layers": len(layers) - 1,
        "d_in": d_in,
        "use_lp": bool(use_lp),
        "ibp_total_dead": int(ibp_res["total_dead"]),
        "crown_total_dead": int(crown_res["total_dead"]),
        "crown_dead_per_layer": [len(xs) for xs in crown_res["dead_per_layer"]],
        "n_delta_tensors": len(deltas),
    }


def tool_migrate_outliers(
    weights_path: str,
    mode: str,
    out_path: str,
    alpha: float = 0.85,
    outlier_threshold: float = 1.3,
    only_shrink_outliers: bool = True,
    zero_centered_norm: bool = True,
    layers: Sequence[int] | None = None,
) -> dict[str, Any]:
    """Data-free SmoothQuant outlier scale migration across Transformer SwiGLU layers.

    Modes:
      - ``"norm_to_mlp"``: migrate scales from `post_attention_layernorm` to (`gate_proj`, `up_proj`).
      - ``"up_to_down"``: migrate scales from `up_proj` rows to `down_proj` columns.
    """
    m = mode.strip().lower()
    dom_pfx = dominant_layer_prefix(weights_path)
    idx = list_weight_shapes(weights_path, limit=20_000)
    names = [t["name"] for t in idx["tensors"]]
    backbone_names = [n for n in names if not dom_pfx or n.startswith(dom_pfx)]

    layer_re = re.compile(r"layers\.(\d+)\.mlp\.up_proj\.weight$")
    all_layers = sorted({int(mt.group(1)) for n in backbone_names for mt in [layer_re.search(n)] if mt})
    if not all_layers:
        raise KeyError(f"No Transformer SwiGLU layers found in {weights_path}.")
    target_layers = sorted(set(all_layers) & {int(l) for l in layers}) if layers else all_layers

    deltas: dict[str, np.ndarray] = {}
    all_scales: list[np.ndarray] = []

    if m == "norm_to_mlp":
        emb_cands = [n for n in backbone_names if n.endswith("embed_tokens.weight")] or [
            n for n in names if n.endswith("embed_tokens.weight")
        ]
        if not emb_cands:
            raise KeyError(f"embed_tokens.weight not found in {weights_path}.")
        emb = load_weight_tensors(weights_path, [sorted(emb_cands, key=len)[0]])[sorted(emb_cands, key=len)[0]]
        d_model = emb.shape[1]

        # Collect backbone writer matrices sequentially up to each target layer
        writer_names: list[tuple[int, str]] = []
        w_re = re.compile(r"layers\.(\d+)\.(?:self_attn\.o_proj|linear_attn\.out_proj|mlp\.down_proj)\.weight$")
        for n in backbone_names:
            mt = w_re.search(n)
            if mt:
                writer_names.append((int(mt.group(1)), n))
        writer_names.sort()

        loaded_writers: dict[str, np.ndarray] = {}
        for lay in target_layers:
            keys = resolve_swiglu_layer_keys(weights_path, lay, prefix=dom_pfx)
            for req in ("norm", "gate", "up"):
                if req not in keys:
                    raise KeyError(f"Layer {lay} missing {req!r} in {weights_path}.")
            l_w = load_weight_tensors(weights_path, [keys["norm"], keys["gate"], keys["up"]])
            up_writers: list[np.ndarray] = []
            for wl, wn in writer_names:
                if wl < lay or (wl == lay and "down_proj" not in wn):
                    if wn not in loaded_writers:
                        loaded_writers[wn] = load_weight_tensors(weights_path, [wn])[wn]
                    if loaded_writers[wn].shape[0] == d_model:
                        up_writers.append(loaded_writers[wn])
            act_rms = residual_channel_rms(emb, up_writers)
            mig = analytical_scale_migrate(
                producer=l_w[keys["norm"]],
                consumers=[l_w[keys["gate"]], l_w[keys["up"]]],
                act_proxy=act_rms,
                alpha=float(alpha),
                producer_is_norm=True,
                zero_centered_norm=bool(zero_centered_norm),
                normalize_median=True,
                only_shrink_outliers=bool(only_shrink_outliers),
                outlier_threshold=float(outlier_threshold),
            )
            deltas[keys["norm"]] = mig["delta_producer"]
            deltas[keys["gate"]] = mig["delta_consumers"][0]
            deltas[keys["up"]] = mig["delta_consumers"][1]
            all_scales.append(mig["scales"])

    elif m == "up_to_down":
        for lay in target_layers:
            keys = resolve_swiglu_layer_keys(weights_path, lay, prefix=dom_pfx)
            for req in ("gate", "up", "down"):
                if req not in keys:
                    raise KeyError(f"Layer {lay} missing {req!r} in {weights_path}.")
            l_w = load_weight_tensors(weights_path, [keys["gate"], keys["up"], keys["down"]])
            wg, wu, wd = l_w[keys["gate"]], l_w[keys["up"]], l_w[keys["down"]]
            # Analytical intermediate magnitude proxy: ||w_gate,j||_2 * ||w_up,j||_2
            g_norm = np.linalg.norm(wg.astype(np.float64), axis=1)
            u_norm = np.linalg.norm(wu.astype(np.float64), axis=1)
            act_proxy = np.maximum(g_norm * u_norm, 1e-8)
            mig = analytical_scale_migrate(
                producer=wu,
                consumers=[wd],
                act_proxy=act_proxy,
                alpha=float(alpha),
                producer_is_norm=False,
                zero_centered_norm=False,
                normalize_median=True,
                only_shrink_outliers=bool(only_shrink_outliers),
                outlier_threshold=float(outlier_threshold),
            )
            deltas[keys["up"]] = mig["delta_producer"]
            deltas[keys["down"]] = mig["delta_consumers"][0]
            all_scales.append(mig["scales"])
    else:
        raise ValueError(f"Unknown migration mode {mode!r}; choose 'norm_to_mlp' or 'up_to_down'.")

    saved = save_delta_npz(out_path, deltas)
    scale_diag = check_scale_migration(np.concatenate(all_scales))
    return {
        "out_path": str(saved),
        "mode": m,
        "n_layers": len(target_layers),
        "n_delta_tensors": len(deltas),
        "alpha": float(alpha),
        "outlier_threshold": float(outlier_threshold),
        "only_shrink_outliers": bool(only_shrink_outliers),
        **scale_diag,
    }


def tool_obs_prune(
    weights_path: str,
    params: Sequence[str],
    out_path: str,
    ridge_frac: float = 1e-4,
    zero_centered_norm: bool = True,
) -> dict[str, Any]:
    """Data-free analytical covariance + bit-exact block-4 OBS 2:4 pruning."""
    idx = list_weight_shapes(weights_path, limit=10_000)
    names = [t["name"] for t in idx["tensors"]]
    emb_cands = [n for n in names if n.endswith("embed_tokens.weight")]
    emb = load_weight_tensors(weights_path, [sorted(emb_cands, key=len)[0]])[sorted(emb_cands, key=len)[0]] if emb_cands else None

    deltas: dict[str, np.ndarray] = {}
    summary: list[dict[str, Any]] = []
    for pname in params:
        w = load_weight_tensors(weights_path, [pname])[pname]
        mt = re.search(r"layers\.(\d+)\.mlp\.(gate_proj|up_proj|down_proj)\.weight$", pname)
        if mt and emb is not None:
            lay = int(mt.group(1))
            proj = mt.group(2)
            keys = resolve_swiglu_layer_keys(weights_path, lay)
            norm_w = load_weight_tensors(weights_path, [keys["norm"]])[keys["norm"]] if "norm" in keys else None
            h_res = residual_covariance_matrix(emb, [], norm_weight=norm_w, zero_centered_norm=zero_centered_norm)
            if proj == "down_proj" and "gate" in keys and "up" in keys:
                gw = load_weight_tensors(weights_path, [keys["gate"], keys["up"]])
                h_cov = swiglu_block4_covariance(gw[keys["gate"]], gw[keys["up"]], h_res)
            else:
                h_cov = h_res
        else:
            h_cov = np.ones(w.shape[1], dtype=np.float64)
        res = block_2_4_obs_prune(w, h_cov, ridge_frac=float(ridge_frac))
        deltas[pname] = res["delta_w"]
        summary.append({
            "param": pname,
            "shape": list(w.shape),
            "quad_loss": round(float(res["quad_loss"]), 6),
        })
    saved = save_delta_npz(out_path, deltas)
    return {
        "out_path": str(saved),
        "n_tensors": len(deltas),
        "results": summary,
    }


def tool_check_patch(
    delta_path: str,
    weights_path: str | None = None,
    max_l0: float | None = None,
    max_rank: int | None = None,
) -> dict[str, Any]:
    """Run static pre-flight verification on a candidate `.npz` delta."""
    return inspect_delta_patch(
        delta_path=delta_path,
        weights_path=weights_path,
        max_l0=max_l0,
        max_rank=max_rank,
    )
