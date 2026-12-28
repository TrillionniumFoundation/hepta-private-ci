"""One fixed head construction and complete-vocabulary numerical diagnostics."""
import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def construct(hidden, parent_head, targets, settings):
    h32, w32 = np.asarray(hidden), np.asarray(parent_head)
    targets = np.asarray(targets, dtype=np.int64)
    require(h32.dtype == w32.dtype == np.dtype("float32"), "original F32 hidden/head required")
    require(h32.ndim == w32.ndim == 2 and h32.shape[0] == 2 and
            h32.shape[1] == w32.shape[1], "two compatible hidden vectors required")
    require(targets.shape == (2,) and len(np.unique(targets)) == 2 and
            np.all((targets >= 0) & (targets < len(w32))), "two distinct vocabulary targets required")
    require(np.isfinite(h32).all() and np.isfinite(w32).all(), "finite parent arrays required")
    # Both operands are promoted BEFORE multiplication; this is an extra readout.
    h = h32.astype(np.float64)
    reference = h @ w32.astype(np.float64).T
    classes = np.sort(targets)
    c = np.zeros((2, 2), dtype=np.float64)
    increases = reference.max(axis=1) + settings["design_margin"] - reference[np.arange(2), targets]
    for row, token in enumerate(targets):
        c[row, int(np.flatnonzero(classes == token)[0])] = increases[row]
    gram = h @ h.T
    arrays = {"hidden_F32": h32.copy(), "H": h, "gram": gram, "C": c,
              "reference_logits_F64": reference, "classes": classes, "targets": targets}
    result = {"accepted": False, "reason": None, "linear_solves_started": 0,
              "linear_solves_completed": 0, "reference_readout_matrix_products": 1,
              "reference_readout_logical_multiplications": 2 * w32.size,
              "classes": classes.tolist(), "target_to_column":
              {str(int(t)): int(np.flatnonzero(classes == t)[0]) for t in targets}}
    if not all(np.isfinite(value).all() for value in (reference, c, gram)):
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
        dual = np.linalg.solve(gram, c)
    except np.linalg.LinAlgError as error:
        result.update(reason="direct_solve_failed", error=str(error))
        return result, arrays
    result["linear_solves_completed"] = 1
    delta = h.T @ dual
    residual = h @ delta - c
    arrays.update(dual=dual, proposal_delta=delta, equality_residual=residual)
    residual_norm = float(np.linalg.norm(residual))
    threshold = settings["equality_residual_relative_tolerance"] * max(1.0, float(np.linalg.norm(c)))
    result.update(equality_residual_norm=residual_norm, equality_residual_threshold=threshold,
                  proposal_frobenius=float(np.linalg.norm(delta)),
                  numerical_energy=0.5 * float(np.sum(delta * delta)))
    result["accepted"] = bool(np.isfinite(delta).all() and np.isfinite(residual_norm)
                              and residual_norm <= threshold)
    result["reason"] = "accepted" if result["accepted"] else "nonfinite_or_equality_residual_gate"
    return result, arrays


def token_margin(logits, target):
    z = np.asarray(logits, dtype=np.float64)
    require(z.ndim == 1 and len(z) > 1 and 0 <= target < len(z) and
            np.isfinite(z).all(), "finite full-vocabulary vector required")
    competitors = z.copy()
    competitors[target] = -np.inf
    winner = int(np.argmax(z))
    return {"target": int(target), "argmax": winner,
            "target_logit": float(z[target]), "maximum_competitor_logit": float(competitors.max()),
            "target_margin": float(z[target] - competitors.max()),
            "target_is_argmax": winner == target}


def panel_metrics(logits, labels, eos, parent_logits=None):
    z, labels = np.asarray(logits, dtype=np.float64), np.asarray(labels, dtype=np.int64)
    require(z.ndim == 2 and labels.shape == (len(z),) and len(z) > 0 and
            z.shape[1] > 1 and np.isfinite(z).all() and
            np.all((labels >= 0) & (labels < z.shape[1])), "complete finite panel logits required")
    maximum = z.max(axis=1)
    nll = maximum + np.log(np.exp(z - maximum[:, None]).sum(axis=1)) - z[np.arange(len(z)), labels]
    top1 = z.argmax(axis=1)
    reference = z if parent_logits is None else np.asarray(parent_logits, dtype=np.float64)
    require(reference.shape == z.shape and np.isfinite(reference).all(), "matching parent panel required")
    old_winners = reference.argmax(axis=1)
    competitors = z.copy()
    competitors[np.arange(len(z)), old_winners] = -np.inf
    margins = z[np.arange(len(z)), old_winners] - competitors.max(axis=1)
    changed = top1 != old_winners
    rows = [{"row": i, "label": int(labels[i]), "nll": float(nll[i]),
             "top1": int(top1[i]), "old_winner": int(old_winners[i]),
             "old_winner_margin": float(margins[i]), "top1_changed": bool(changed[i]),
             "eos_top1": bool(top1[i] == eos)} for i in range(len(z))]
    if parent_logits is not None:
        pmax = reference.max(axis=1)
        pnll = pmax + np.log(np.exp(reference - pmax[:, None]).sum(axis=1)) - reference[np.arange(len(z)), labels]
        for row, change in zip(rows, nll - pnll):
            row["nll_change"] = float(change)
    return {"rows": rows, "mean_nll": float(nll.mean()),
            "top1_changed_count": int(changed.sum()), "eos_top1_count": int((top1 == eos).sum()),
            "minimum_old_winner_margin": float(margins.min()),
            "top1_preserved": bool(not changed.any())}
