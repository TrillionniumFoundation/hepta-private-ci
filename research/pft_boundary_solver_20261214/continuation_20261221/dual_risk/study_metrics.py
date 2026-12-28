"""Exact frozen-vocabulary metrics, conditional on the archived fixed features."""
import numpy as np
from scipy.special import logsumexp


def evaluate_panel(cache, prefix, update):
    h = np.asarray(cache[prefix + '_hidden'], dtype=np.float64)
    selected = np.asarray(cache[prefix + '_selected_logits'], dtype=np.float64)
    outside = np.asarray(cache[prefix + '_frozen_logmass'], dtype=np.float64)
    target = np.asarray(cache[prefix + '_label_logits'], dtype=np.float64)
    labels, writable = cache[prefix + '_labels'], cache['writable']
    shift = h @ update
    old_norm = logsumexp(np.column_stack((selected, outside)), axis=1)
    new_norm = logsumexp(np.column_stack((selected + shift, outside)), axis=1)
    positions = {int(token): i for i, token in enumerate(writable)}
    target_shift = np.array([shift[i, positions[int(y)]] if int(y) in positions else 0.
                             for i, y in enumerate(labels)])
    old_nll = old_norm - target
    new_nll = new_norm - target - target_shift
    delta = new_nll - old_nll
    p0 = np.exp(selected - old_norm[:, None])
    kl = new_norm - old_norm - np.sum(p0 * shift, axis=1)
    risk = float(.5 * np.sum(shift * shift) / len(h))
    return {
        'rows': len(h), 'parent_mean_nll': float(np.mean(old_nll)),
        'candidate_mean_nll': float(np.mean(new_nll)), 'mean_nll_change': float(np.mean(delta)),
        'mean_forward_kl': float(np.mean(kl)), 'maximum_absolute_logit_shift': float(np.max(np.abs(shift))),
        'path_nll': float(np.sum(new_nll)), 'path_probability': float(np.exp(-np.sum(new_nll))),
        'empirical_risk': risk, 'all_label_mean_nll_absolute_bound': float(2 * np.sqrt(risk)),
        'metric_scope': 'float64 fixed-feature counterfactual; no new model forward',
    }


def installation_update(parent_rows, update):
    """Simulate exact F32 weight storage, not the model's subsequent GEMM."""
    parent = np.asarray(parent_rows, dtype=np.float32)
    installed = (parent.astype(np.float64) + update.T).astype(np.float32)
    if not np.isfinite(installed).all():
        raise FloatingPointError('F32 storage overflow')
    return (installed.astype(np.float64) - parent.astype(np.float64)).T
