"""Stable finite entropic aggregation and its first pullback, for fixed kappa>0."""
import numpy as np


def entropic(log_policy, values, kappa):
    """Rows are probability laws; -inf marks an explicitly absent action.

    The returned posterior is a derivative coefficient, not a second action
    policy for deployment. Every supported positive mass must be representable.
    """
    log_policy = np.asarray(log_policy, dtype=np.float64)
    values = np.asarray(values, dtype=np.float64)
    if (log_policy.ndim != 2 or not all(log_policy.shape) or log_policy.shape != values.shape
            or not np.isfinite(values).all() or not np.isfinite(kappa) or kappa <= 0
            or np.any(np.isnan(log_policy)) or np.any(np.isposinf(log_policy))):
        raise ValueError("invalid finite entropic aggregation inputs")
    support = np.isfinite(log_policy)
    if np.any(~np.any(support, axis=1)):
        raise ValueError("an entropic row has empty support")
    policy = np.exp(log_policy)
    if (np.any(policy[support] == 0) or not np.isfinite(policy).all()
            or not np.allclose(policy.sum(axis=1), 1., rtol=0, atol=2e-13)):
        raise FloatingPointError("unrepresentable or unnormalized action probabilities")
    scores = log_policy-kappa*values
    maximum = np.max(scores, axis=1, keepdims=True)
    unnormalized = np.exp(scores-maximum)
    total = np.sum(unnormalized, axis=1, keepdims=True)
    posterior = unnormalized/total
    value = -(maximum[:, 0]+np.log(total[:, 0]))/kappa
    if (not np.isfinite(value).all() or not np.isfinite(posterior).all()
            or np.any(posterior[support] == 0)):
        raise FloatingPointError("unrepresentable exact conditional risk coefficients")
    return value, posterior, policy


def credit_product(left, right):
    """Reject nonzero derivative credit lost completely through multiplication."""
    left, right = np.broadcast_arrays(np.asarray(left), np.asarray(right))
    product = left*right
    if (not np.isfinite(product).all()
            or np.any((left != 0) & (right != 0) & (product == 0))):
        raise FloatingPointError("unrepresentable recursive derivative credit product")
    return product


def pullback(value_bar, posterior, policy, kappa):
    value_bar = np.asarray(value_bar, dtype=np.float64)
    if value_bar.shape != posterior.shape[:1] or not np.isfinite(value_bar).all():
        raise ValueError("invalid recursive value cotangent")
    q_bar = credit_product(value_bar[:, None], posterior)
    logits_bar = credit_product(value_bar[:, None], (policy-posterior)/kappa)
    return q_bar, logits_bar
