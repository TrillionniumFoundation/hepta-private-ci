"""Known-feature analytic construction; no global-QP or unknown-field claim."""
import numpy as np
from reference import one_row_construct as ref

PARAMETERS = ("base_ln_weight", "base_ln_bias", "base_w1", "base_b1", "a1", "b1", "base_w3", "base_b3", "a3", "b3")


def selected_rows(head):
    w = ref.f64(head, "head")
    if w.ndim != 1 or w.size < 5:
        raise ValueError("head needs at least one selectable row")
    result = np.flatnonzero((np.arange(w.size) >= 4) & (w != 0))
    if result.size == 0:
        raise ValueError("no_nonzero_selected_head")
    return result


def target_logits(slots, choices=7):
    slots = np.asarray(slots)
    if slots.ndim != 1 or not np.issubdtype(slots.dtype, np.integer) or choices != 7:
        raise ValueError("bound slots and seven choices required")
    if np.any(slots < 0) or np.any(slots >= choices):
        raise ValueError("slot out of range")
    p = np.full((slots.size, choices), 99/6000, dtype=np.float64)
    p[np.arange(slots.size), slots] = 901/1000
    return np.log(p)


def group_matrix(groups, choices):
    if type(groups) is not int or type(choices) is not int or min(groups, choices) < 1:
        raise ValueError("nonempty equal-size groups required")
    return np.repeat(np.eye(groups, dtype=np.float64), choices, axis=0)


def squared_norm(value):
    result = float(np.sum(np.square(value)))
    if not np.isfinite(result):
        raise ValueError("nonfinite_squared_norm")
    return result


def norm_decomposition(k, residual, w, kappa):
    s = squared_norm(w)
    if s <= 0:
        raise ValueError("head_norm_underflow_or_zero")
    unconstrained = (k @ residual)[:, None]*w[None, :]/s
    shift = (k @ np.ones(k.shape[1]))[:, None]*kappa[None, :]
    cross = float(2*np.sum(unconstrained*shift))
    return {"unconstrained_squared": squared_norm(unconstrained),
            "common_shift_squared": squared_norm(shift), "actual_cross_term": cross,
            "sum_with_cross_squared": squared_norm(unconstrained)+squared_norm(shift)+cross}


def construct(h, z0, c, targets, w, floor=6.0):
    h, z0, c, targets, w = [ref.f64(x, n) for x, n in
        [(h, "H"), (z0, "Z0"), (c, "c"), (targets, "targets"), (w, "head")]]
    if h.ndim != 3 or z0.ndim != 3 or z0.shape[:2] != h.shape[:2]:
        raise ValueError("group feature/preactivation shape mismatch")
    if c.shape != h.shape[:2] or targets.shape != c.shape or w.shape != (z0.shape[2],):
        raise ValueError("fixed contribution/target/head shape mismatch")
    if not np.isfinite(floor) or floor < 0 or w.size == 0:
        raise ValueError("nonnegative finite floor and nonempty head required")
    if np.any(w == 0):
        raise ValueError("selected coefficients must be nonzero")
    g, q, width = h.shape
    hh, zz = h.reshape(-1, width), z0.reshape(g*q, -1)
    u, sv, vt = ref.factorize(hh)
    k = vt.T @ (u.T/sv[:, None])
    indicator = group_matrix(g, q)
    design = k @ indicator
    gu, gs, gvt = np.linalg.svd(design, full_matrices=False)
    cutoff = np.finfo(np.float64).eps*max(design.shape)*gs[0]
    if not np.isfinite(gs).all() or not np.all(gs > cutoff):
        raise ValueError("gauge_full_column_rank_guard_failed")
    s = squared_norm(w)
    if s <= 0:
        raise ValueError("head_norm_underflow_or_zero")
    r = targets.reshape(-1)-c.reshape(-1)-zz @ w
    gamma = gvt.T @ ((gu.T @ (-k @ r))/gs)
    adjusted = r+indicator @ gamma
    y0 = zz+adjusted[:, None]*w[None, :]/s
    kappa = np.maximum(0.0, floor-y0.min(axis=0))
    y = y0+kappa[None, :]
    final_gamma = gamma+float(w @ kappa)
    zstar, bracket = ref.invert_positive(y)
    delta = (k @ (zstar-zz)).T
    surrogate = k @ (y-zz)
    for a in (k, r, gamma, adjusted, y0, kappa, y, final_gamma, zstar, delta, surrogate):
        if not np.isfinite(a).all():
            raise ValueError("nonfinite_construction")
    terms = norm_decomposition(k, adjusted, w, kappa)
    direct = squared_norm(surrogate)
    arrays = {"K": k, "H_singular_values": sv, "KS_singular_values": gs,
        "Z0_selected": zz, "fixed_contribution": c, "targets": targets,
        "r": r, "adjusted_r": adjusted, "initial_gamma": gamma, "final_gamma": final_gamma,
        "Y0": y0, "kappa": kappa, "Y": y, "Z_star": zstar, **bracket}
    checks = {"all_H_and_KS_singular_directions_used": True, "selected_rows_count": w.size,
        "H_rank_cutoff": float(np.finfo(float).eps*max(hh.shape)*sv[0]), "KS_rank_cutoff": float(cutoff),
        "right_inverse_max_abs_residual": float(np.max(np.abs(hh @ k-np.eye(g*q)))),
        "row_space_projection_max_abs_residual": float(np.max(np.abs(k-vt.T @ (vt @ k)))),
        "gauge_stationarity_max_abs_residual": float(np.max(np.abs(design.T @ (k @ adjusted)))),
        "minimum_activation": float(y.min()), "activation_floor_met_in_binary64": bool(np.all(y >= floor)),
        "activation_target_max_abs_residual": float(np.max(np.abs(y @ w+c.reshape(-1)-targets.reshape(-1)-indicator @ final_gamma))),
        "inverse_max_abs_residual": float(np.max(np.abs(ref.gelu(zstar)-y))),
        "preactivation_max_abs_residual": float(np.max(np.abs(hh @ delta.T-(zstar-zz)))),
        "bisection_iterations": 64, "floating_bracket_checks_passed": True,
        "norm_decomposition": {**terms, "direct_surrogate_squared": direct,
            "decomposition_difference": direct-terms["sum_with_cross_squared"],
            "true_prestorage_update_squared": squared_norm(delta),
            "inverse_correction_squared": squared_norm(k @ (zstar-y))},
        "global_QP_optimality_proved": False, "rigorous_interval_bound": False}
    return delta, arrays, checks


def fixed_graph(data):
    z0, logits = ref.reference(data)
    selected = selected_rows(data["head"])
    mask = np.ones(data["head"].size, dtype=bool)
    mask[selected] = False
    # The unselected contribution uses the actual GELU activation, not Z0.
    c = ref.gelu(z0[..., mask]) @ data["head"][mask]+data["base_b3"][0]
    return selected, z0, c, logits


def full_body_norm(data):
    physical = data["base_w1"].copy()
    physical[:4] += data["b1"] @ data["a1"]
    return float(np.sqrt(squared_norm(physical)))


def physical_update(data, new_w1):
    delta = np.asarray(new_w1, dtype=np.float64)-data["base_w1"]
    norm = float(np.sqrt(squared_norm(delta)))
    scale = full_body_norm(data)
    return {"physical_update_frobenius_norm": norm, "physical_update_squared": squared_norm(delta),
            "original_full_physical_body_norm": scale,
            "relative_to_full_physical_body": norm/scale if scale > 0 else None,
            "radius_constraint": None}


def parameter_arrays(data, new_w1=None):
    arrays = {k: np.array(data[k], dtype=np.float32, copy=True, order="C") for k in PARAMETERS}
    if new_w1 is not None:
        if new_w1.dtype != np.float32 or new_w1.shape != arrays["base_w1"].shape:
            raise ValueError("stored complete body shape or dtype mismatch")
        arrays["base_w1"] = new_w1.copy()
    return arrays


def parameter_binding(original, actual, expected_w1, selected):
    if set(original) != set(PARAMETERS) or set(actual) != set(PARAMETERS):
        raise ValueError("complete scorer parameter coverage required")
    out = {}
    mask = np.ones(original["base_w1"].shape[0], dtype=bool)
    mask[selected] = False
    for key in PARAMETERS:
        a, old = actual[key], original[key]
        expected = expected_w1 if key == "base_w1" else old
        if a.dtype != np.float32 or a.shape != old.shape:
            raise ValueError("final parameter shape/dtype changed: "+key)
        out[key] = {"shape": list(a.shape), "dtype": str(a.dtype),
                    "original_sha256": ref.array_sha(old), "actual_sha256": ref.array_sha(a),
                    "expected_sha256": ref.array_sha(expected),
                    "exact_expected_bytes": ref.array_sha(a) == ref.array_sha(expected)}
    unchanged = np.array_equal(actual["base_w1"][mask].view(np.uint32),
                               original["base_w1"][mask].view(np.uint32))
    return {"fields": out, "all_fields_match_expected": all(r["exact_expected_bytes"] for r in out.values()),
            "unselected_base_rows_bitwise_unchanged": bool(unchanged),
            "complete_scorer_parameter_buffer_scope": True,
            "encoder_parameters_loaded_or_archived": False}
