"""Float64 descriptive feature metrics; targets never enter generation decisions."""
import numpy as np

def evaluate(standardized, target_standardized, gallery_raw, mean, std):
    generated = np.asarray(standardized, dtype=np.float64)
    target = np.asarray(target_standardized, dtype=np.float64)
    gallery = np.asarray(gallery_raw, dtype=np.float64)
    raw = generated * np.asarray(std, dtype=np.float64) + np.asarray(mean, dtype=np.float64)
    if generated.shape != (8, 768) or target.shape != generated.shape or gallery.shape != generated.shape:
        raise AssertionError("Exact metric cohort geometry")
    if not all(np.isfinite(x).all() for x in (generated, target, gallery, raw)):
        raise AssertionError("Nonfinite feature metrics")
    norm, gallery_norm = np.linalg.norm(raw, axis=1), np.linalg.norm(gallery, axis=1)
    defined = (norm[:, None] > 0) & (gallery_norm[None] > 0)
    score = np.full((8, 8), np.nan, dtype=np.float64)
    products = raw @ gallery.T
    denominator = norm[:, None] * gallery_norm[None]
    np.divide(products, denominator, out=score, where=defined)
    order = np.argsort(-np.where(defined, score, -np.inf), axis=1, kind="stable")
    ranks = np.empty_like(order)
    ranks[np.arange(8)[:, None], order] = np.arange(1, 9)[None]
    diagonal = np.arange(8)
    shifted = (diagonal + 1) % 8
    target_defined = defined[diagonal, diagonal]
    target_rank = np.where(target_defined, ranks[diagonal, diagonal], 9)
    context_rank = np.where(defined[diagonal, shifted], ranks[diagonal, shifted], 9)
    return {
        "generated_standardized": np.asarray(standardized, dtype=np.float32),
        "reconstructed_raw_float64": raw,
        "standardized_mse": ((generated - target) ** 2).mean(1),
        "raw_target_cosine": score[diagonal, diagonal],
        "gallery_cosine": score, "gallery_defined": defined, "gallery_order": order,
        "target_defined": target_defined, "target_rank": target_rank, "shifted_context_rank": context_rank,
        "recall_at_1": target_defined & (target_rank <= 1),
        "recall_at_3": target_defined & (target_rank <= 3),
        "reciprocal_rank": np.where(target_defined, 1. / target_rank, 0.),
        "standardized_norm": np.linalg.norm(generated, axis=1), "raw_norm": norm}

def summarize(values):
    valid = values["target_defined"]
    return {"requests": 8, "defined_target_cosines": int(valid.sum()),
            "standardized_mse": float(values["standardized_mse"].mean()),
            "raw_target_cosine_valid_mean": float(values["raw_target_cosine"][valid].mean()) if valid.any() else None,
            "recall_at_1": float(values["recall_at_1"].mean()),
            "recall_at_3": float(values["recall_at_3"].mean()),
            "mean_reciprocal_rank": float(values["reciprocal_rank"].mean()),
            "mean_target_rank": float(values["target_rank"].mean()),
            "mean_shifted_context_rank": float(values["shifted_context_rank"].mean()),
            "mean_standardized_norm": float(values["standardized_norm"].mean()),
            "mean_raw_norm": float(values["raw_norm"].mean())}

def paired(matched, cyclic):
    valid = matched["target_defined"] & cyclic["target_defined"]
    cosine = np.where(valid, matched["raw_target_cosine"] - cyclic["raw_target_cosine"], np.nan)
    return {"mse_reduction": cyclic["standardized_mse"] - matched["standardized_mse"],
            "raw_target_cosine_gain": cosine, "cosine_pair_defined": valid,
            "recall_at_1_gain": matched["recall_at_1"].astype(np.int64) - cyclic["recall_at_1"].astype(np.int64),
            "recall_at_3_gain": matched["recall_at_3"].astype(np.int64) - cyclic["recall_at_3"].astype(np.int64),
            "reciprocal_rank_gain": matched["reciprocal_rank"] - cyclic["reciprocal_rank"]}
