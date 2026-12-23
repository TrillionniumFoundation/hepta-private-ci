"""Full-vocabulary convex field objective; no backbone differentiation."""

import time

import numpy as np
from scipy.special import logsumexp


def task_weights(task_ids):
    ids, counts = np.unique(task_ids, return_counts=True)
    count = dict(zip(ids.tolist(), counts.tolist()))
    return np.array([1.0 / (len(ids) * count[t]) for t in task_ids])


def features(hidden, basis):
    projected = np.asarray(hidden, dtype=np.float64) @ basis
    projected /= np.maximum(1.0, np.linalg.norm(projected, axis=1))[:, None]
    return np.column_stack((np.ones(len(projected)), projected)) / np.sqrt(2.0)


class ConvexField:
    """Task-weighted CE plus fixed parent KL plus one Frobenius penalty."""

    def __init__(self, train, protection, mu, gamma, bias_only=False):
        self.train = train
        self.protection = protection
        self.mu = float(mu)
        self.gamma = float(gamma)
        self.columns = 1 if bias_only else train['phi'].shape[1]
        self.vocabulary = train['z'].shape[1]
        self.train_weight = task_weights(train['task'])
        self.protect_weight = task_weights(protection['task'])
        self.calls = 0
        self.kernel_seconds = 0.0
        self.row_evaluations = 0
        self.protect_probability = []
        self.protect_log_probability = []
        for start in range(0, len(protection['z']), 16):
            z = protection['z'][start:start + 16].astype(np.float64)
            lp = z - logsumexp(z, axis=1, keepdims=True)
            self.protect_probability.append(np.exp(lp))
            self.protect_log_probability.append(lp)

    @property
    def shape(self):
        return self.vocabulary, self.columns

    def value_gradient(self, flat):
        start_time = time.perf_counter()
        matrix = flat.reshape(self.shape)
        value = self.mu * np.sum(matrix * matrix) / 2.0
        gradient = self.mu * matrix.copy()
        train = self.train
        for start in range(0, len(train['z']), 16):
            stop = start + 16
            phi = train['phi'][start:stop, :self.columns]
            z = train['z'][start:stop].astype(np.float64) + phi @ matrix.T
            lp = z - logsumexp(z, axis=1, keepdims=True)
            labels = train['y'][start:stop]
            weight = self.train_weight[start:stop]
            value -= np.dot(weight, lp[np.arange(len(z)), labels])
            probability = np.exp(lp)
            probability[np.arange(len(z)), labels] -= 1.0
            gradient += (probability * weight[:, None]).T @ phi
        protect = self.protection
        for block, start in enumerate(range(0, len(protect['z']), 16)):
            stop = start + 16
            phi = protect['phi'][start:stop, :self.columns]
            z = protect['z'][start:stop].astype(np.float64) + phi @ matrix.T
            lp = z - logsumexp(z, axis=1, keepdims=True)
            p0 = self.protect_probability[block]
            weight = self.gamma * self.protect_weight[start:stop]
            value += np.dot(weight, np.sum(p0 * (self.protect_log_probability[block] - lp), axis=1))
            gradient += ((np.exp(lp) - p0) * weight[:, None]).T @ phi
        self.calls += 1
        self.row_evaluations += len(train['z']) + len(protect['z'])
        self.kernel_seconds += time.perf_counter() - start_time
        return float(value), gradient.ravel()


def evaluate(data, matrix):
    """Evaluate the declared F64-add/F32-store deployment on every vocab word."""
    nll, kl, changed, maximum_rounding, parent_nll = [], [], [], [], []
    columns = matrix.shape[1]
    for start in range(0, len(data['z']), 16):
        stop = start + 16
        z0 = data['z'][start:stop].astype(np.float64)
        phi = data['phi'][start:stop, :columns]
        exact = z0 + phi @ matrix.T
        stored = exact.astype(np.float32).astype(np.float64)
        lp0 = z0 - logsumexp(z0, axis=1, keepdims=True)
        lp = stored - logsumexp(stored, axis=1, keepdims=True)
        labels = data['y'][start:stop]
        idx = np.arange(len(z0))
        nll.extend((-lp[idx, labels]).tolist())
        parent_nll.extend((-lp0[idx, labels]).tolist())
        kl.extend(np.sum(np.exp(lp0) * (lp0 - lp), axis=1).tolist())
        changed.extend((np.argmax(z0, axis=1) != np.argmax(stored, axis=1)).tolist())
        maximum_rounding.append(float(np.max(np.abs(exact - stored))))
    nll, parent_nll, kl = map(np.asarray, (nll, parent_nll, kl))
    weight = task_weights(data['task'])
    task_rows = []
    for task in np.unique(data['task']):
        take = data['task'] == task
        task_rows.append({'task': int(task), 'nll': float(nll[take].mean()),
                          'parent_nll': float(parent_nll[take].mean()),
                          'delta_nll': float((nll[take] - parent_nll[take]).mean()),
                          'kl': float(kl[take].mean())})
    return {'nll': float(weight @ nll), 'parent_nll': float(weight @ parent_nll),
            'delta_nll': float(weight @ (nll - parent_nll)), 'kl': float(weight @ kl),
            'argmax_changes': int(sum(changed)), 'rows': len(nll),
            'tasks': len(task_rows), 'task_rows': task_rows,
            'maximum_logit_store_error': max(maximum_rounding, default=0.0)}
