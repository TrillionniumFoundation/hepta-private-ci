"""Apply the frozen complete-vocabulary metrics one row at a time."""
import importlib.util
import math
from pathlib import Path

import numpy as np

_original = None


def original():
    global _original
    if _original is None:
        path = Path(__file__).resolve().parent.parent / 'probability_boundary/run_model_experiment.py'
        spec = importlib.util.spec_from_file_location('frozen_probability_metrics', path)
        _original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_original)
    return _original


def target_metrics(parent, candidate, targets, probabilities, writable, boundary):
    parent, candidate = np.asarray(parent), np.asarray(candidate)
    if parent.ndim != 2 or parent.shape != candidate.shape or not len(parent):
        raise ValueError('nonempty matching logits required')
    parts = [original().target_metrics(parent[i:i+1], candidate[i:i+1],
             targets[i:i+1], probabilities[i:i+1], writable, boundary[i:i+1])
             for i in range(len(parent))]
    vector_keys = ['teacher_target_log_probabilities', 'teacher_target_probabilities',
                   'target_to_actual_full_vocabulary_kl', 'full_vocabulary_kl_error_upper_bound',
                   'teacher_top1']
    result = {key: [value for part in parts for value in part[key]] for key in vector_keys}
    logp = np.asarray(result['teacher_target_log_probabilities'])
    desired = np.log(probabilities)
    kl = np.asarray(result['target_to_actual_full_vocabulary_kl'])
    bound = np.asarray(result['full_vocabulary_kl_error_upper_bound'])
    result.update(teacher_path_log_probability=float(logp.sum()),
                  teacher_path_probability=math.exp(float(logp.sum())),
                  desired_path_log_probability=float(desired.sum()),
                  path_log_probability_error=float(logp.sum()-desired.sum()),
                  max_abs_token_log_probability_error=float(np.abs(logp-desired).max()),
                  max_target_to_actual_full_vocabulary_kl=float(kl.max()),
                  min_target_to_actual_full_vocabulary_kl=float(kl.min()),
                  max_kl_minus_bound=float((kl-bound).max()),
                  max_abs_full_vocabulary_logit_residual=max(p['max_abs_full_vocabulary_logit_residual'] for p in parts),
                  max_abs_nonwritable_logit_change=max(p['max_abs_nonwritable_logit_change'] for p in parts),
                  actual_full_vocabulary_logits_sha256=original().array_digest(candidate),
                  arithmetic='full_vocabulary_float64_metrics_of_actual_float32_forwards')
    return result


def panel_metrics(parent, candidate, labels):
    parent, candidate = np.asarray(parent), np.asarray(candidate)
    if parent.ndim != 2 or parent.shape != candidate.shape or not len(parent):
        raise ValueError('nonempty matching panel logits required')
    parts = [original().panel_metrics(parent[i:i+1], candidate[i:i+1], labels[i:i+1])
             for i in range(len(parent))]
    changes = np.asarray([x for part in parts for x in part['nll_changes']])
    drift = np.asarray([x for part in parts for x in part['row_max_logit_drift']])
    kl = np.asarray([x for part in parts for x in part['forward_kl']])
    return {'rows': len(labels), 'parent_mean_nll': float(np.mean([p['parent_mean_nll'] for p in parts])),
            'candidate_mean_nll': float(np.mean([p['candidate_mean_nll'] for p in parts])),
            'mean_nll_change': float(changes.mean()), 'nll_changes': changes.tolist(),
            'max_abs_nll_change': float(np.abs(changes).max()),
            'top1_changes': sum(p['top1_changes'] for p in parts),
            'max_logit_drift': float(drift.max()), 'row_max_logit_drift': drift.tolist(),
            'mean_forward_kl': float(kl.mean()), 'forward_kl': kl.tolist(),
            'actual_full_vocabulary_logits_sha256': original().array_digest(candidate)}
