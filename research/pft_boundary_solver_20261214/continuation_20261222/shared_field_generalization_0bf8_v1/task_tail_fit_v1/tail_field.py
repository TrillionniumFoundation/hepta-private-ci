"""Cached convex task-tail field; no model inference or held-out data."""

from pathlib import Path
import numpy as np

from runtime_support import digest_file


def logp(z):
    maximum = np.max(z, axis=1, keepdims=True)
    return z - (maximum + np.log(np.sum(np.exp(z - maximum), axis=1, keepdims=True)))


def project_capped(y, cap):
    lo, hi = float(np.min(y) - cap), float(np.max(y))
    for _ in range(160):
        mid = (lo + hi) / 2.0
        if mid == lo or mid == hi:
            break
        if float(np.clip(y - mid, 0.0, cap).sum()) > 1.0:
            lo = mid
        else:
            hi = mid
    tau = (lo + hi) / 2.0
    return np.clip(y - tau, 0.0, cap), tau


def projection_diagnostics(q, d, eta, cap, tau):
    q0 = np.full(len(q), 1.0 / len(q))
    s, nu = d - eta * (q - q0), eta * tau
    free = (q > 1e-12) & (q < cap - 1e-12)
    low, high = q <= 1e-12, q >= cap - 1e-12
    stationarity = max(float(np.max(np.abs(s[free] - nu), initial=0)),
                       float(np.max(s[low] - nu, initial=0)),
                       float(np.max(nu - s[high], initial=0)))
    return {'mass_error': abs(float(q.sum()) - 1.0),
            'box_violation': max(float(np.max(-q)), float(np.max(q - cap)), 0.0),
            'stationarity_residual': stationarity,
            'inner_linearization_gap': float(np.sort(s)[-8:].mean() - s @ q),
            'tau': tau, 'dual_nu': nu}


def load_inputs(directory, protocol):
    directory = Path(directory)
    for name, spec in protocol['inputs'].items():
        path = directory / name
        if path.stat().st_size != spec['bytes'] or digest_file(path) != spec['sha256']:
            raise ValueError('original input identity mismatch: ' + name)
    with np.load(directory / 'FIT_INPUTS.npz', allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in protocol['input_arrays']}
    for name, spec in protocol['input_arrays'].items():
        value = arrays[name]
        if list(value.shape) != spec['shape'] or value.dtype.str != spec['dtype']:
            raise ValueError('input shape/dtype mismatch: ' + name)
        if not np.isfinite(value).all():
            raise ValueError('nonfinite original input: ' + name)
    # The original COEFFICIENTS file is pinned, not used as a warm start.
    return {part: {key: arrays[part + '_' + key] for key in ('z', 'phi', 'y', 'task')}
            for part in ('train', 'protection')}


class CachedTailField:
    def __init__(self, data, protocol, ledger, columns=9, shared=None):
        self.train, self.protect = data['train'], data['protection']
        self.mu, self.gamma, self.eta = protocol['mu'], protocol['gamma'], protocol['eta']
        self.n, self.k = protocol['tasks'], protocol['tail_tasks']
        self.cap, self.q0 = 1.0 / self.k, np.full(self.n, 1.0 / self.n)
        self.shape, self.ledger = (50304, columns), ledger
        if shared is not None:
            for name in ('task_ids', 'inverse', 'counts', 'protection_weight',
                         'parent_task_ce', 'parent_lp', 'parent_p'):
                setattr(self, name, getattr(shared, name))
            return
        self.task_ids, self.inverse, self.counts = np.unique(
            self.train['task'], return_inverse=True, return_counts=True)
        if len(self.task_ids) != self.n or len(self.train['z']) != 64:
            raise ValueError('exact 32-task/64-row training contract required')
        if not np.all((self.train['y'] >= 0) & (self.train['y'] < 50304)):
            raise ValueError('label outside vocabulary')
        ids, inverse, counts = np.unique(self.protect['task'], return_inverse=True, return_counts=True)
        self.protection_weight = self.gamma / (len(ids) * counts[inverse])
        self.parent_lp, self.parent_p = [], []
        call = ledger.begin('prepare_shared_core', 'parent_reference')
        try:
            baseline = []
            for first in range(0, 64, 16):
                lp = logp(self.train['z'][first:first + 16].astype(np.float64))
                ledger.rows(call, len(lp))
                baseline.extend((-lp[np.arange(len(lp)), self.train['y'][first:first + 16]]).tolist())
            self.parent_task_ce = np.bincount(self.inverse, weights=baseline, minlength=self.n) / self.counts
            for first in range(0, 32, 16):
                lp = logp(self.protect['z'][first:first + 16].astype(np.float64))
                ledger.rows(call, len(lp))
                self.parent_lp.append(lp)
                self.parent_p.append(np.exp(lp))
            ledger.end(call, {'parent_mean_ce': float(self.parent_task_ce.mean())})
        except Exception as error:
            ledger.fail(call, error)
            raise

    def value_gradient(self, flat, purpose):
        call = self.ledger.begin(purpose, 'value_and_full_gradient')
        try:
            matrix = np.asarray(flat, dtype=np.float64).reshape(self.shape)
            if not np.isfinite(matrix).all():
                raise ValueError('nonfinite coefficient matrix')
            columns = self.shape[1]
            ce_rows, probabilities = [], []
            for first in range(0, 64, 16):
                phi = self.train['phi'][first:first + 16, :columns]
                z = self.train['z'][first:first + 16].astype(np.float64) + phi @ matrix.T
                lp = logp(z)
                self.ledger.rows(call, len(lp))
                ce_rows.extend((-lp[np.arange(len(lp)), self.train['y'][first:first + 16]]).tolist())
                probabilities.append(np.exp(lp))
            task_ce = np.bincount(self.inverse, weights=ce_rows, minlength=self.n) / self.counts
            delta = task_ce - self.parent_task_ce
            q, tau = project_capped(self.q0 + delta / self.eta, self.cap)
            q_info = projection_diagnostics(q, delta, self.eta, self.cap, tau)
            if q_info['mass_error'] > 1e-12 or q_info['box_violation'] > 1e-12:
                raise ArithmeticError('capped-simplex feasibility failed')
            gradient = self.mu * matrix.copy()
            row_weight = q[self.inverse] / self.counts[self.inverse]
            for block, first in enumerate(range(0, 64, 16)):
                probability = probabilities[block]
                probability[np.arange(len(probability)), self.train['y'][first:first + 16]] -= 1.0
                gradient += (probability * row_weight[first:first + 16, None]).T @ self.train['phi'][first:first + 16, :columns]
            kl = 0.0
            for block, first in enumerate(range(0, 32, 16)):
                phi = self.protect['phi'][first:first + 16, :columns]
                z = self.protect['z'][first:first + 16].astype(np.float64) + phi @ matrix.T
                lp = logp(z)
                self.ledger.rows(call, len(lp))
                weight = self.protection_weight[first:first + 16]
                kl += float(weight @ np.sum(self.parent_p[block] * (self.parent_lp[block] - lp), axis=1))
                gradient += ((np.exp(lp) - self.parent_p[block]) * weight[:, None]).T @ phi
            regularizer = float(self.mu * np.sum(matrix * matrix) / 2.0)
            linear_tail = float(q @ delta)
            penalty = float(self.eta * np.sum((q - self.q0) ** 2) / 2.0)
            nonsmooth_tail = float(np.sort(delta)[-self.k:].mean())
            zeta = nonsmooth_tail - linear_tail
            residual_squared = float(np.sum(gradient * gradient))
            smooth = regularizer + kl + linear_tail - penalty
            diagnostic = {'smooth_objective': smooth,
                          'original_objective': regularizer + kl + nonsmooth_tail,
                          'regularizer': regularizer, 'gamma_protection_kl': kl,
                          'protection_kl': kl / self.gamma, 'linear_tail': linear_tail,
                          'nonsmooth_tail': nonsmooth_tail, 'smoothing_penalty': penalty,
                          'zeta': zeta, 'residual_squared': residual_squared,
                          'residual': float(np.sqrt(residual_squared)),
                          'formal_original_gap': zeta + residual_squared / (2.0 * self.mu),
                          'mean_delta': float(delta.mean()), 'parent_mean_ce': float(self.parent_task_ce.mean()),
                          'q': q.tolist(), 'd': delta.tolist(), 'task_ce': task_ce.tolist(),
                          'projection': q_info, 'diagnostic_is_interval_bound': False}
            if not np.isfinite(gradient).all() or not np.isfinite(smooth):
                raise ArithmeticError('nonfinite objective or gradient')
            self.ledger.end(call, diagnostic)
            return smooth, gradient.ravel(), diagnostic
        except Exception as error:
            self.ledger.fail(call, error)
            raise
