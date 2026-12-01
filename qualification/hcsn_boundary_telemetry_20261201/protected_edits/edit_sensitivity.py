"""Measure protected-point and protected-tangent edits in a native HCSN price bank."""
import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
import sklearn
from scipy.linalg import cho_factor, cho_solve, null_space
from scipy.optimize import minimize
from scipy.special import expit, ndtr, ndtri
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

SEEDS = (3209, 5939, 6637, 7867, 9973)
ANCHOR_COUNTS = (0, 8, 16, 24, 32, 48, 72, 96, 97, 128)
CHANGED = [3, 8]
WIDTH = 48
SCALES = np.array([1 / 64, 1 / 32, 1 / 16, 1 / 8, 1 / 4])
EDIT_RIDGE = 0.1
P_LOW, P_HIGH = 0.15, 0.85


def hit(z):
    m = np.logaddexp(0., -z)
    return 2 * ndtr(-m)


def hit_slope(z):
    m = np.logaddexp(0., -z)
    return np.sqrt(2 / np.pi) * np.exp(-0.5 * m**2) * expit(-z)


def inverse_hit(p):
    return -np.log(np.expm1(-ndtri(p / 2)))


def ridge(x, y, alpha):
    if x.shape[1] == 0:
        return np.empty((0, y.shape[1]))
    # Work in the smaller of feature and example space for the same ridge optimum.
    if x.shape[0] < x.shape[1]:
        gram = x @ x.T + alpha * np.eye(x.shape[0])
        return x.T @ cho_solve(cho_factor(gram), y)
    gram = x.T @ x + alpha * np.eye(x.shape[1])
    return cho_solve(cho_factor(gram), x.T @ y)


def target_matrix(y):
    return np.where(y[:, None] == np.arange(10), P_HIGH, P_LOW)


def image_tangents(x):
    # Zero-padded left/right and top/bottom adjacent pixel finite differences.
    b = np.pad(x.reshape(-1, 8, 8), ((0, 0), (1, 1), (1, 1)))
    h = .5 * (b[:, 1:-1, 2:] - b[:, 1:-1, :-2])
    v = .5 * (b[:, 2:, 1:-1] - b[:, :-2, 1:-1])
    return h.reshape(-1, 64), v.reshape(-1, 64)


class Bank:
    def __init__(self, prices, rng, fit):
        self.prices = prices
        self.mean = fit.mean(axis=0)
        self.sd = np.maximum(fit.std(axis=0), .10)
        self.projection = rng.normal(size=(fit.shape[1], WIDTH)) / np.sqrt(fit.shape[1])
        self.bias = rng.normal(scale=.35, size=WIDTH)
        raw = self._raw(fit)
        self.shift = raw.mean(axis=0)
        self.unit = np.maximum(raw.std(axis=0), 1e-6)

    def _raw(self, x, tangents=()):
        sig = expit((x - self.mean) / self.sd @ self.projection + self.bias)
        vals = self.prices(.08 + .72 * sig, bool(tangents))
        raw = np.column_stack(vals[:2])
        if not tangents:
            return raw
        rows = []
        for t in tangents:
            dm = .72 * sig * (1 - sig) * (t / self.sd @ self.projection)
            rows.append(np.column_stack((vals[2] * dm, vals[3] * dm)))
        return raw, rows

    def keys(self, x):
        return np.column_stack(((self._raw(x) - self.shift) / self.unit, np.ones(len(x))))

    def keys_and_tangents(self, x):
        raw, deriv = self._raw(x, image_tangents(x))
        return np.vstack((
            np.column_stack(((raw - self.shift) / self.unit, np.ones(len(x)))),
            *[np.column_stack((r / self.unit, np.zeros(len(x)))) for r in deriv],
        ))


def split(y, rng):
    parent, edit, anchors, test = [], [], [], []
    for label in range(10):
        idx = rng.permutation(np.flatnonzero(y == label))
        parent.extend(idx[:70])
        if label in CHANGED:
            edit.extend(idx[70:88])
        else:
            anchors.append(idx[70:114])
        test.extend(idx[114:])
    return tuple(np.asarray(j) for j in (parent, edit, np.array(anchors).T.ravel(), test))


def bp(x, z, prob, alpha):
    shape = (x.shape[1], prob.shape[1])
    if not shape[0]:
        return np.empty(shape), 0, True

    def objective(vector):
        u = vector.reshape(shape)
        pz = z + x @ u
        pred = hit(pz)
        err = pred - prob
        cost = .5 * ((err**2).sum() + alpha * (u**2).sum())
        gradient = x.T @ (err * hit_slope(pz)) + alpha * u
        return cost, gradient.ravel()

    result = minimize(objective, np.zeros(shape).ravel(), jac=True, method="L-BFGS-B",
                      options=dict(maxiter=300, ftol=1e-12, gtol=1e-8, maxls=40))
    return result.x.reshape(shape), int(result.nit), bool(result.success)


def sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def one(seed, x, labels, prices):
    rng = np.random.default_rng(seed)
    parent, edit, ai, test = split(labels, rng)
    bank = Bank(prices, rng, x[parent])
    kb = bank.keys(x[parent])
    weights = ridge(kb, inverse_hit(target_matrix(labels[parent])), 1.)
    test_keys = bank.keys(x[test])
    test_z = test_keys @ weights
    parent_pred = test_z.argmax(axis=1)
    changed = np.isin(labels[test], CHANGED)
    new_target = labels[test].copy()
    new_target[changed] = 11 - new_target[changed]
    edit_prob = target_matrix(11 - labels[edit])[:, CHANGED]
    anchor = x[ai[:8]]
    ah, av = image_tangents(anchor)
    direction = (ah + av) / np.sqrt(2)
    k0 = bank.keys(anchor)
    kd = [bank.keys(anchor + s * direction) - k0 for s in SCALES]
    tangent_check_h = bank.keys_and_tangents(anchor)[8:16]
    step = .00001
    recon = (bank.keys(anchor + step * ah) - bank.keys(anchor - step * ah)) / (2 * step)
    derivative_error = np.max(abs(recon - tangent_check_h))
    assert derivative_error < 3e-6
    parent_meta = dict(seed=seed, parent_size=len(parent), edit_size=len(edit),
                       parent_split=sha(parent.astype('<i8')), test_split=sha(test.astype('<i8')),
                       edited_test_size=int(changed.sum()), old_test_size=int((~changed).sum()),
                       old_parent_accuracy=float((parent_pred[~changed] == labels[test][~changed]).mean()),
                       changed_parent_accuracy=float((parent_pred[changed] == new_target[changed]).mean()),
                       all_old_parent_accuracy=float((parent_pred == labels[test]).mean()),
                       feature_derivative_check=float(derivative_error))
    rows = []
    settings = [('value', r) for r in ANCHOR_COUNTS] + [('jet', r) for r in (8, 16, 32)]
    for mode, n_anchor in settings:
        start = perf_counter()
        ke = bank.keys(x[edit])
        if n_anchor == 0:
            a = np.zeros((0, ke.shape[1]))
        elif mode == 'jet':
            a = bank.keys_and_tangents(x[ai[:n_anchor]])
        else:
            a = bank.keys(x[ai[:n_anchor]])
        feature_s = perf_counter() - start
        start = perf_counter()
        q = null_space(a) if len(a) else np.eye(ke.shape[1])
        xp = ke @ q
        z = ke @ weights[:, CHANGED]
        r = inverse_hit(edit_prob) - z
        setup_s = perf_counter() - start
        if q.shape[1]:
            u, s, _ = np.linalg.svd(xp, full_matrices=False)
            rank = int((s > s.max() * np.finfo(float).eps * max(xp.shape)).sum())
            infeasible = r - u[:, :rank] @ (u[:, :rank].T @ r)
        else:
            rank = 0
            infeasible = r
        floor = np.linalg.norm(infeasible) / np.linalg.norm(r)
        bp_alpha = EDIT_RIDGE * hit_slope((inverse_hit(P_HIGH) + inverse_hit(P_LOW)) / 2)**2
        for method in ('direct', 'bp_brier'):
            tfit = perf_counter()
            if method == 'direct':
                coef = ridge(xp, r, EDIT_RIDGE)
                iters, converged = 1 if q.shape[1] else 0, True
            else:
                coef, iters, converged = bp(xp, z, edit_prob, bp_alpha)
            delta = q @ coef
            solve_s = perf_counter() - tfit
            proposed = test_z.copy()
            proposed[:, CHANGED] += test_keys @ delta
            pred = proposed.argmax(axis=1)
            drift = float(np.max(abs(a @ delta))) if len(a) else 0.
            if len(a):
                assert drift < 1e-9
            leaks = [float(np.sqrt(np.mean((k @ delta)**2))) for k in kd]
            order = float(np.log2(leaks[1] / leaks[0])) if leaks[0] > 1e-12 else None
            res = np.linalg.norm(xp @ coef - r) / np.linalg.norm(r)
            assert res + 1e-12 >= floor
            rows.append(dict(mode=mode, anchors=n_anchor, constraints=len(a), remaining=q.shape[1],
                             edit_design_rank=rank, method=method, iterations=iters, converged=converged,
                             required_residual_floor=float(floor), inverse_residual=float(res),
                             edit_brier=float(np.mean((hit(z + xp @ coef) - edit_prob)**2)),
                             protected_abs_drift=drift, diagnostic_shift_rms=leaks,
                             local_displacement_order=order, changed_test=float((pred[changed] == new_target[changed]).mean()),
                             old_test=float((pred[~changed] == labels[test][~changed]).mean()),
                             old_prediction_preservation=float((pred[~changed] == parent_pred[~changed]).mean()),
                             edit_feature_s=feature_s, edit_setup_s=setup_s, edit_solve_s=solve_s,
                             edit_combined_s=feature_s + setup_s + solve_s))
    return dict(**parent_meta, rows=rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--price-dir', type=Path, default=Path(__file__).resolve().parents[2] / 'hcsn_stopped_voltage_20261201' / 'deep-native-direct')
    p.add_argument('--output', type=Path, default=Path('results.json'))
    a = p.parse_args()
    sys.path.insert(0, str(a.price_dir.resolve()))
    from native_graph import CELL, prices
    ds = load_digits()
    x = ds.data / 16.
    pz = np.linspace(-4, 4, 21)
    assert np.max(np.abs(inverse_hit(hit(pz)) - pz)) < 1e-11
    assert np.max(np.abs((hit(pz + 1e-6) - hit(pz - 1e-6)) / 2e-6 - hit_slope(pz))) < 1e-9
    start = perf_counter()
    with threadpool_limits(limits=1):
        records = [one(s, x, ds.target, prices) for s in SEEDS]
    report = dict(seed_list=SEEDS, numpy=np.__version__, scipy=scipy.__version__, sklearn=sklearn.__version__,
                  python=sys.version, machine=platform.platform(), architecture=platform.machine(),
                  pid=os.getpid(), source_commit='c3d8073bf2d190c2c276642ba2e7b8643399d1af',
                  base_boundary=CELL.boundary, dataset_raw_float64_sha256=sha(ds.data.astype('<f8')),
                  labels_sha256=sha(ds.target.astype('<i8')), epsilon=SCALES.tolist(),
                  seconds=perf_counter()-start, runs=records)
    a.output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(f'Completed {sum(len(r["rows"]) for r in records)} fits in {report["seconds"]:.3f} seconds.')


if __name__ == '__main__':
    main()
