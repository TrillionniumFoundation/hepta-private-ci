"""Fixed-profile ideal simplex Brier envelope; no labels or consumer call."""
from rational_words import Q, need, bounded, pair, parameter, bump

def ranges(doc, c):
    p = doc["child_artifact_consumer"]["price_calibration"]
    need(p["profile_id"] == "8090d993d55edf69e86639f053f02c78325e3f0e01f4351a76ba85ea89a9ec3c", "PRICE_PROFILE")
    prior = [parameter(x) for x in p["train_prior_probs"]]
    mean = [parameter(x) for x in p["mean_training_raw_probs"]]
    w = parameter(p["model_weight"])
    need(len(prior) == len(mean) == 7 and 0 < w <= 1, "PRICE_PARAMETERS")
    a = [bounded(x - w * y) for x, y in zip(prior, mean)]
    need(all(x >= 0 for x in a), "NEGATIVE_INTERCEPT")
    s = sum(a, Q(0)) + w
    need(s > 0, "NORMALIZER")
    ell, beta = [bounded(x / s) for x in a], bounded(w / s)
    need(0 < beta <= 1 and sum(ell, Q(0)) + beta == 1, "SIMPLEX")
    rows = []
    for t in range(7):
        bump(c, "price_class_bound_attempts")
        floor = (1 - ell[t] - beta) ** 2 + sum((ell[j] ** 2 for j in range(7) if j != t), Q(0))
        width = 2 * beta * (1 - ell[t] + max(ell[j] for j in range(7) if j != t))
        rows.append({"target_class": t, "ideal_min_Brier": pair(floor),
                     "ideal_max_Brier": pair(floor + width),
                     "ideal_max_pairwise_Brier_change": pair(width)})
        bump(c, "price_class_bounds_completed")
    return {"profile_id": p["profile_id"], "weight": pair(w),
            "ideal_normalizer": pair(s), "effective_beta": pair(beta),
            "ell": [pair(x) for x in ell], "per_class": rows,
            "labels_used": 0, "original_apply_calls": 0,
            "original_apply_uniform_error": None, "actual_Brier_range_qualified": False,
            "machine_error_rule": "For |qhat-q|inf<=e add 4e+7e^2 per Brier; twice for a range.",
            "neural_vertices_attainable_claimed": False}
