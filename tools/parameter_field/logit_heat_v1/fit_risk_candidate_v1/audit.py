"""Independent scalar postcheck: raw active endpoints and saved-style residual."""
import math
import numpy as np


def scalar_lse(values):
    values = [float(v) for v in values]
    if not values or not all(math.isfinite(v) for v in values):
        raise ValueError("finite nonempty logsumexp")
    m = max(values)
    return m + math.log(math.fsum(math.exp(v - m) for v in values))


def postcheck(geometry, u, arrays, vocabulary):
    """No ReducedRisk/MarginSystem evaluation; ordinary F64, not interval proof."""
    coefficients = geometry.coefficients(u)
    columns = [int(v) for v in arrays["active_columns"]]
    lookup = {v: j for j, v in enumerate(columns)}
    def residual(hidden):
        diff = np.asarray(hidden)[:, None, :] - geometry.centers[None, :, :]
        squared = np.sum(diff * diff, axis=2, dtype=np.float64)
        return np.exp(-squared / (2 * geometry.variance)) @ coefficients
    fit_delta = residual(arrays["fit_hidden"])
    edit_delta = residual(arrays["edit_hidden"])
    protected_delta = residual(arrays["protected_hidden"])
    changes, moments, kls, endpoint_drift = [], [], [], []
    for i, nominal in enumerate(fit_delta):
        old = np.asarray(arrays["fit_parent_active_logits"][i])
        new = old + nominal
        actual = new - old
        outside = float(arrays["fit_parent_logsumexp_outside"][i])
        old_z, new_z = scalar_lse([outside, *old]), scalar_lse([outside, *new])
        label = lookup.get(int(arrays["fit_labels"][i]))
        label_delta = 0.0 if label is None else float(actual[label])
        moment = math.fsum(math.exp(float(a) - old_z) * float(d)
                           for a, d in zip(old, actual))
        changes.append(new_z - old_z - label_delta)
        kls.append(new_z - old_z - moment)
        moments.append(moment - label_delta)
        endpoint_drift.append(float(np.max(np.abs(actual - nominal))))
    index = np.asarray(arrays["fit_article_index"])
    na = len(np.unique(index))
    article = [math.fsum(changes[i] for i in np.flatnonzero(index == a)) / 2
               for a in range(na)]
    tail = sorted(article, reverse=True)[:na // 4]
    margins = []
    for i, delta in enumerate(edit_delta):
        endpoint = np.asarray(arrays["edit_parent_active_logits"][i]) + delta
        target = int(arrays["edit_target_ids"][i])
        j = lookup.get(target)
        target_value = (float(arrays["edit_parent_target_logits"][i])
                        if j is None else float(endpoint[j]))
        rivals = [float(endpoint[k]) for k, token in enumerate(columns) if token != target]
        rivals.append(float(arrays["edit_outside_rival_max"][i]))
        margins.append(target_value - max(rivals))
    return {
        "scope": "independent scalar F64 check of compressed full-vocabulary cache and saved-style coefficient arithmetic; no saved-byte or F32 claim",
        "row_nll_change": changes, "article_nll_change": article,
        "mean_nll_change": math.fsum(changes) / len(changes),
        "quarter_cvar": math.fsum(tail) / len(tail),
        "mean_kl": math.fsum(kls) / len(kls),
        "mean_directional_moment": math.fsum(moments) / len(moments),
        "target_margins": margins, "minimum_target_margin": min(margins),
        "max_protection_residual": float(np.max(np.abs(protected_delta))),
        "max_endpoint_addition_delta_drift": max(endpoint_drift),
    }
