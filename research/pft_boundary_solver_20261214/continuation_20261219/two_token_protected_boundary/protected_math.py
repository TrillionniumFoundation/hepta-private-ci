"""One fixed 18-row equality solve and independently observed protection gates."""
import numpy as np

from boundary_math import panel_metrics, require


def construct(hidden, protection_hidden, parent_head, targets, settings):
    h32, p32, w32 = map(np.asarray, (hidden, protection_hidden, parent_head))
    targets = np.asarray(targets, dtype=np.int64)
    require(h32.dtype == p32.dtype == w32.dtype == np.dtype("float32"), "original F32 hidden/head required")
    rows, width = settings["constraint_matrix_shape"]
    require(h32.shape == (2, width) and p32.shape == (rows - 2, width) and
            w32.ndim == 2 and w32.shape[1] == width, "registered target/protection/head shapes required")
    require(targets.shape == (2,) and len(np.unique(targets)) == 2 and
            np.all((targets >= 0) & (targets < len(w32))), "two distinct vocabulary targets required")
    require(all(np.isfinite(value).all() for value in (h32, p32, w32)), "finite parent arrays required")
    h, p = h32.astype(np.float64), p32.astype(np.float64)
    reference = h @ w32.astype(np.float64).T
    classes = np.sort(targets)
    c = np.zeros((2, 2), dtype=np.float64)
    increases = reference.max(axis=1) + settings["design_margin"] - reference[np.arange(2), targets]
    for row, token in enumerate(targets):
        c[row, int(np.flatnonzero(classes == token)[0])] = increases[row]
    a = np.concatenate([h, p], axis=0)
    b = np.concatenate([c, np.zeros((len(p), 2), dtype=np.float64)], axis=0)
    gram = a @ a.T
    arrays = {"target_hidden_F32": h32.copy(), "protection_hidden_F32": p32.copy(),
              "H": h, "P": p, "A": a, "B": b, "gram": gram, "C": c,
              "reference_logits_F64": reference, "classes": classes, "targets": targets}
    result = {"accepted": False, "reason": None, "linear_solves_started": 0,
        "linear_solves_completed": 0, "reference_readout_matrix_products": 1,
        "reference_readout_logical_multiplications": 2 * w32.size,
        "constraint_rows": len(a), "scalar_equalities": int(b.size),
        "protection_rows": len(p), "constraint_rows_dropped": False,
        "classes": classes.tolist(), "target_to_column":
        {str(int(t)): int(np.flatnonzero(classes == t)[0]) for t in targets}}
    if not all(np.isfinite(value).all() for value in (reference, b, gram)):
        result["reason"] = "nonfinite_reference_or_gram"
        return result, arrays
    eigenvalues = np.linalg.eigvalsh(gram)
    arrays["gram_eigenvalues"] = eigenvalues
    condition = float(eigenvalues[-1] / eigenvalues[0]) if eigenvalues[0] > 0 else None
    result.update(gram_eigenvalues=eigenvalues.tolist(), gram_condition=condition)
    if not np.isfinite(eigenvalues).all() or eigenvalues[0] <= 0:
        result["reason"] = "gram_not_numerically_positive_definite"
        return result, arrays
    if not np.isfinite(condition) or condition > settings["gram_condition_max"]:
        result["reason"] = "gram_condition_limit"
        return result, arrays
    result["linear_solves_started"] = 1
    try:
        dual = np.linalg.solve(gram, b)
    except np.linalg.LinAlgError as error:
        result.update(reason="direct_solve_failed", error=str(error))
        return result, arrays
    result["linear_solves_completed"] = 1
    delta = a.T @ dual
    residual = a @ delta - b
    arrays.update(dual=dual, proposal_delta=delta, equality_residual=residual)
    residual_norm = float(np.linalg.norm(residual))
    threshold = settings["equality_residual_relative_tolerance"] * max(1.0, float(np.linalg.norm(b)))
    result.update(equality_residual_norm=residual_norm, equality_residual_threshold=threshold,
        target_equality_residual_norm=float(np.linalg.norm(residual[:2])),
        protection_equality_residual_norm=float(np.linalg.norm(residual[2:])),
        protection_equality_residual_max_abs=float(np.max(np.abs(residual[2:]))),
        proposal_frobenius=float(np.linalg.norm(delta)), numerical_energy=0.5 * float(np.sum(delta * delta)))
    result["accepted"] = bool(np.isfinite(delta).all() and np.isfinite(residual_norm) and residual_norm <= threshold)
    result["reason"] = "accepted" if result["accepted"] else "nonfinite_or_equality_residual_gate"
    return result, arrays


def assess_protection(parent_logits, candidate_logits, labels, eos, settings):
    parent, candidate = np.asarray(parent_logits, dtype=np.float64), np.asarray(candidate_logits, dtype=np.float64)
    require(parent.ndim == 2 and parent.shape == candidate.shape and len(parent) == len(settings["rows"])
            and np.isfinite(parent).all() and np.isfinite(candidate).all(), "same finite complete protection panel required")
    metrics = panel_metrics(candidate, labels, eos, parent)
    drift = np.abs(candidate - parent)
    per_row = drift.max(axis=1)
    tokens = drift.argmax(axis=1)
    maximum = float(per_row.max())
    location = np.unravel_index(int(drift.argmax()), drift.shape)
    nll_changes = np.asarray([row["nll_change"] for row in metrics["rows"]], dtype=np.float64)
    nll_maximum = float(np.max(np.abs(nll_changes)))
    for row, value, token in zip(metrics["rows"], per_row, tokens):
        row.update(full_vocabulary_max_abs_logit_drift=float(value), maximum_drift_token=int(token))
    gates = {
        "protected_logit_drift_passed": bool(maximum <= settings["maximum_full_vocabulary_absolute_logit_drift"]),
        "protected_top1_preserved": metrics["top1_preserved"],
        "protected_nll_consistency_passed": bool(nll_maximum <= settings["maximum_absolute_nll_change_consistency_limit"])}
    return {"metrics": metrics, "gates": gates, "protected_boundary_solved": all(gates.values()),
        "full_vocabulary_max_abs_logit_drift": maximum,
        "maximum_drift_location": {"row": int(location[0]), "token": int(location[1])},
        "maximum_absolute_nll_change": nll_maximum, "mean_nll_change": float(nll_changes.mean()),
        "registered_logit_drift_limit": settings["maximum_full_vocabulary_absolute_logit_drift"],
        "registered_nll_consistency_limit": settings["maximum_absolute_nll_change_consistency_limit"],
        "nll_lipschitz_hypothesis_observed_numerically": gates["protected_logit_drift_passed"],
        "exact_real_nll_bound_given_registered_drift": 2 * settings["maximum_full_vocabulary_absolute_logit_drift"],
        "directed_rounding_certificate": False, "all_vocabulary_entries_compared": int(drift.size)}
