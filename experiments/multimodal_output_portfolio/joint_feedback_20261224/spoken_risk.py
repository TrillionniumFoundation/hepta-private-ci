"""Per-record delivery scores and sharp order tests under finite-population contamination."""
import numpy as np
from scipy.special import logsumexp
from audience_utility import SPANS
from bounded_risk import PRIMARY, curve
from dates_opt import FEES
from debit import PRICES, UNIT
from rebalance_price import RISK, probability
from resource_opt import require

NAMES = ("text", "image", "energy", "motion", "cost", "negative_return", "bounded", "exp_log",
         "accuracy", "exact")


def prices(pred, truth, charge, p, scale):
    """One vote-free delivered deadline. p is the independent evaluation signal."""
    n = len(truth)
    require(truth.shape == (n, 360) and pred.shape == (n, 378), "paired outputs")
    text = pred[:, :216].reshape(-1, 8, 27)
    target = truth[:, :216].reshape(-1, 8, 27)
    hit = text.argmax(-1) == target.argmax(-1)
    terms = [.5*((text-target)**2).sum(2).mean(1)]
    at = 216
    for k, (l, r) in enumerate(SPANS[1:]):
        size = r-l-6
        terms.append(((pred[:, l:r-6]-truth[:, at:at+size])**2).mean(1)/scale[k])
        at += size
    loss = np.stack(terms, 1)
    y = 1.-loss.sum(1)/8.-loss.max(1)/2.-charge
    value = curve(y, p, PRIMARY)[0]
    low, high = RISK
    log = np.logaddexp(np.log((1.-p)/low)-low*y, np.log(p/high)-high*y)
    result = np.column_stack((loss, charge, -y, value, log, hit.mean(1), hit.all(1)))
    require(at == 360 and np.isfinite(result).all(), "finite quality")
    return result


def merge(metrics):
    """Average outcomes over both training seed and deadline. Preserve the log moment."""
    require(metrics.shape[-3:] == (3, 4, len(NAMES)), "mixture")
    out = metrics.mean((-3, -2))
    out[..., 7] = logsumexp(metrics[..., 7], axis=(-2, -1))-np.log(12.)
    return out


def radius(average, top):
    require(np.isfinite([average, top]).all() and average <= top+1.e-10*max(1., abs(top)), "support")
    limit = None if average > 0. else (1. if top <= 0. else -average/(top-average))
    return dict(average=float(average), worst=float(top), stress=float((511.*average+top)/512.),
                radius=None if limit is None else float(limit))


def envelope(candidate, original, groups):
    """Use a single positive scaling for a pair of exponential moments, avoiding exp overflow."""
    n = len(candidate)
    require(candidate.shape == original.shape == (n, len(NAMES)), "rows")
    a = candidate[:, :8].copy()
    b = original[:, :8].copy()
    scale = max(a[:, 7].max(), b[:, 7].max())
    delta = a-b
    # Subtract exp(a)-exp(b) without cancellation for small gaps.
    high = np.maximum(a[:, 7], b[:, 7])
    gap = delta[:, 7].copy()
    delta[:, 7] = np.sign(gap)*np.exp(high-scale)*(-np.expm1(-abs(gap)))
    require(not ((gap != 0.) & (delta[:, 7] == 0.)).any(), "exponential underflow")
    by_actor = np.stack([delta[groups == i].mean(0) for i in np.unique(groups)])
    mean = by_actor.mean(0)
    def table(x):
        return {name: radius(mean[i], x[:, i].max()) for i, name in enumerate(NAMES[:8])}
    return dict(exp_log_scale=float(scale), recordings=table(delta), speakers=table(by_actor))
