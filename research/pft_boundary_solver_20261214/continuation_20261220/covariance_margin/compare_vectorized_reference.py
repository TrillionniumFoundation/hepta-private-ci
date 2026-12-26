"""Pre-streaming centered metrics retained for numerical equivalence review."""
import numpy as np
from scipy.special import logsumexp

def compare(parent, candidate, labels):
    old, new = parent.astype(np.float64), candidate.astype(np.float64)
    if old.shape != new.shape or not np.isfinite(old).all() or not np.isfinite(new).all():
        raise ValueError("inconsistent or nonfinite panel logits")
    old_centered = old - old.max(axis=1, keepdims=True)
    new_centered = new - new.max(axis=1, keepdims=True)
    lp = old_centered - logsumexp(old_centered, axis=1, keepdims=True)
    lq = new_centered - logsumexp(new_centered, axis=1, keepdims=True)
    old_nll, new_nll = -lp[np.arange(len(labels)), labels], -lq[np.arange(len(labels)), labels]
    changes = new_nll - old_nll
    kl = np.sum(np.exp(lp) * (lp - lq), axis=1)
    drift = np.max(np.abs(new - old), axis=1)
    if not all(np.isfinite(value).all() for value in (lp, lq, changes, kl, drift)):
        raise FloatingPointError("nonfinite panel metric")
    return {"rows": len(labels), "parent_mean_nll": float(old_nll.mean()),
            "candidate_mean_nll": float(new_nll.mean()), "mean_nll_change": float(changes.mean()),
            "nll_changes": changes.tolist(), "max_abs_nll_change": float(np.abs(changes).max()),
            "top1_changes": int(np.count_nonzero(old.argmax(1) != new.argmax(1))),
            "parent_top1": old.argmax(1).tolist(), "candidate_top1": new.argmax(1).tolist(),
            "max_logit_drift": float(drift.max()), "row_max_logit_drift": drift.tolist(),
            "mean_forward_kl": float(kl.mean()), "forward_kl": kl.tolist()}
