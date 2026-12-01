"""Protect decision margins at full-rank replay keys, optionally fixing local derivatives."""
import argparse
import json
import sys
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.linalg import cho_factor, cho_solve, null_space
from scipy.optimize import minimize
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from edit_sensitivity import (Bank, CHANGED, EDIT_RIDGE, image_tangents, inverse_hit, ridge, split,
                              target_matrix)

SEEDS = (10559, 11887, 13877, 16033, 17807)
FRACTION = .5
OTHERS = [i for i in range(10) if i not in CHANGED]


def inequalities(keys, old_logits):
    """Only two rows per anchor suffice when exactly two score columns may move."""
    g, h = [], []
    for k, scores in zip(keys, old_logits):
        winner = int(scores.argmax())
        rivals = CHANGED if winner not in CHANGED else [
            next(c for c in CHANGED if c != winner), OTHERS[int(scores[OTHERS].argmax())]]
        for rival in rivals:
            row = np.outer([int(c == rival) - int(c == winner) for c in CHANGED], k)
            g.append(row.ravel())
            h.append((1-FRACTION) * (scores[winner]-scores[rival]))
    return np.array(g), np.array(h)


def qp(x, residual, anchor_keys, old_scores):
    # Center the primal quadratic on the unconstrained ridge solution.
    hess = cho_factor(x.T @ x + EDIT_RIDGE * np.eye(x.shape[1]))
    u0 = ridge(x, residual, EDIT_RIDGE)
    g, h = inequalities(anchor_keys, old_scores)
    rows, d = len(h), x.shape[1]
    # Weighted primal normal matrix shared across the two output columns.
    lifted = cho_solve(hess, g.reshape(rows*2, d).T).T.reshape(rows, 2*d)
    gram = lifted @ g.T
    offs = h - g @ u0.T.ravel()

    def dual(v):
        kv = gram @ v
        return .5 * v @ kv + offs @ v, kv + offs

    fit = minimize(dual, np.zeros(len(h)), jac=True, method='L-BFGS-B',
                   bounds=[(0., None)] * len(h),
                   options=dict(maxiter=4000, ftol=2e-15, gtol=1e-9, maxls=50))
    u = (u0.T.ravel() - fit.x @ lifted).reshape(2, d).T
    needed = g @ u.T.ravel()
    violation = needed > h
    scale = min(1., float(np.min(h[violation] / needed[violation])) * (1.-1e-12)) if violation.any() else 1.
    u *= scale

    def primal(v):
        return .5 * (np.sum((x @ v - residual)**2) + EDIT_RIDGE * np.sum(v**2))

    upper = primal(u)
    lower = primal(u0) - dual(fit.x)[0]
    assert lower <= upper + 1e-8
    return u, dict(iterations=int(fit.nit), dual_success=bool(fit.success),
                   relative_duality_gap=float((upper-lower)/max(upper,1.)),
                   max_constraint_excess=float(np.max(g @ u.T.ravel()-h)),
                   primal_feasibility_scale=scale)


def verify_margin(old_s, new_s):
    w = old_s.argmax(1)
    old_gap = old_s[np.arange(len(w)),w,None] - old_s
    new_gap = new_s[np.arange(len(w)),w,None] - new_s
    select = old_gap > 0
    return float((new_gap[select]/old_gap[select]).min())


def case(seed, data, prices):
    x,y = data.data/16.,data.target
    rng = np.random.default_rng(seed)
    p,e,ai,t = split(y,rng)
    parent = Bank(prices,rng,x[p])
    w = ridge(parent.keys(x[p]),inverse_hit(target_matrix(y[p])),1.)
    train_z = inverse_hit(target_matrix(11-y[e])[:,CHANGED])
    kt = parent.keys(x[t])
    old_t = kt @ w
    baseline_pred = old_t.argmax(1)
    changed = np.isin(y[t],CHANGED)
    new_y = np.where(changed,11-y[t],y[t])
    keys = x[ai[:128]]
    h,v = image_tangents(keys[:8])
    moved = parent.keys(keys[:8]+(h+v)/(16*np.sqrt(2))) - parent.keys(keys[:8])
    records = []
    for name in ('unconstrained','semantic_permutation','semantic_permutation_jet','128_exact_scores',
                 '8_jet','128_decisions','128_decisions_8_jet'):
        start = perf_counter()
        k = parent.keys(x[e])
        z = k @ w[:,CHANGED]
        r = train_z-z
        use_jet = 'jet' in name
        # Replay extraction is necessary only when constraints actually use these keys.
        if '128' in name:
            ka = parent.keys(keys)
        if use_jet:
            a = parent.keys_and_tangents(keys[:8])
        elif name == '128_exact_scores':
            a = ka
        else:
            a = np.empty((0,k.shape[1]))
        q = null_space(a) if len(a) else np.eye(k.shape[1])
        timing = perf_counter() - start
        proj = k @ q
        start = perf_counter()
        diag = {}
        if name.startswith('semantic_permutation'):
            delta = q @ (q.T @ (w[:,CHANGED[::-1]]-w[:,CHANGED]))
        elif name.startswith('128_decisions'):
            u,diag = qp(proj,r,ka @ q,ka @ w)
            delta = q @ u
            assert diag['max_constraint_excess'] < 1e-8 and diag['relative_duality_gap'] < 1e-3
        else:
            delta = q @ ridge(proj,r,EDIT_RIDGE)
        update_s = perf_counter()-start
        ka = parent.keys(keys)
        new_w = w.copy(); new_w[:,CHANGED] += delta
        all_logits = kt @ new_w
        pred = all_logits.argmax(1)
        a_old, a_new = ka @ w, ka @ new_w
        ratio = verify_margin(a_old,a_new)
        if name.startswith('128_decisions'):
            assert ratio > FRACTION-1e-7
        if name == '128_exact_scores':
            assert q.shape[1] == 0
        if name == 'semantic_permutation':
            perm = old_t.copy();perm[:,CHANGED] = old_t[:,CHANGED[::-1]]
            assert np.max(abs(perm-all_logits)) < 1e-10
        wrong_old = (~changed)&(baseline_pred!=y[t])
        records.append(dict(name=name, exact_rows=len(a), free_dim=q.shape[1], changed_test=float(
            (pred[changed]==new_y[changed]).mean()), old_test=float((pred[~changed]==y[t][~changed]).mean()),
            old_prediction_retention=float((baseline_pred[~changed]==pred[~changed]).mean()),
            previously_wrong_old_retention=float((baseline_pred[wrong_old]==pred[wrong_old]).mean()),
            anchor_decisions_retained=int((a_old.argmax(1)==a_new.argmax(1)).sum()),
            min_anchor_gap_retention=ratio, anchor_score_drift=float(np.max(abs(a_old-a_new))),
            local_perturbation_rms=float(np.sqrt(np.mean((moved @ delta)**2))),
            edit_inverse_residual=float(np.linalg.norm(k@delta-r)/np.linalg.norm(r)),
            setup_s=timing,update_s=update_s,combined_s=timing+update_s, **diag))
    return dict(seed=seed, records=records,changed_test_rows=int(changed.sum()),
                unchanged_test_rows=int((~changed).sum()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--price-dir', type=Path, default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    p.add_argument('--output', type=Path, default=Path('decision_results.json'))
    args = p.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    data = load_digits()
    with threadpool_limits(limits=1):
        runs = [case(seed,data,prices) for seed in SEEDS]
    args.output.write_text(json.dumps(dict(seeds=SEEDS,required_gap_fraction=FRACTION,runs=runs),
                                      indent=2,allow_nan=False)+'\n')
    print(f'Completed {len(runs)*len(runs[0]["records"])} decision-edit configurations.')
