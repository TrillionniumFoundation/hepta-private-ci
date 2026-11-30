"""Install one class in a frozen receiver and compare exact writes with decision margins."""
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import null_space, solve_triangular
from scipy.optimize import minimize
from sklearn.datasets import load_digits

from receiver import features

CLOCK = time.perf_counter
METHODS = ("none", "equality", "inequality", "lbfgsb", "joint_ridge")


def ridge(x, labels, count):
    reg = np.eye(x.shape[1]); reg[-1, -1] = 0
    return np.linalg.solve(x.T @ x + reg, x.T @ np.eye(count)[labels])


def data():
    digits = load_digits()
    images, labels = digits.images / 16., digits.target
    prefix = np.arange(1000)
    old = prefix[labels[prefix] < 9]
    supports = np.random.default_rng(29371).permutation(prefix[labels[prefix] == 9])[:8]
    anchors = [np.flatnonzero(labels[old] == i)[0] for i in range(9)]
    held = np.arange(1250, len(images))
    return images, labels, old, supports, anchors, held


def problem(old, supports, anchors, required):
    # Work in the metric of old raw-score drift plus ridge. First enforce the
    # exact zero-score anchors. The least-cost solve in these coordinates is Euclidean.
    null = null_space(old[anchors])
    t = old @ null
    hessian = t.T @ t / len(old) + 1.e-4 * np.eye(t.shape[1])
    L = np.linalg.cholesky(hessian)
    transform = solve_triangular(L, null.T, lower=True).T
    a = supports @ transform
    return transform, a, a @ a.T, required


def solve(method, p):
    transform, a, gram, rhs = p
    candidates = 0
    if method == "equality":
        alpha = np.linalg.solve(gram, rhs)
    elif method == "inequality":
        # At most 8 targets. Exhaust all supports until primal and dual feasibility
        # and complementary slackness hold; these conditions imply global optimality.
        for mask in range(1 << len(rhs)):
            ix = np.flatnonzero((mask >> np.arange(len(rhs))) & 1)
            alpha = np.zeros_like(rhs)
            if len(ix):
                alpha[ix] = np.linalg.solve(gram[np.ix_(ix, ix)], rhs[ix])
            candidates += 1
            if (alpha >= -1e-9).all() and (gram @ alpha >= rhs - 1e-9).all():
                break
        else:
            raise RuntimeError("no feasible active set")
    elif method == "lbfgsb":
        def objective(lam):
            # Reverse chain of adjoint linear maps for lambda -> A^T lambda -> 1/2 ||.||^2.
            primal = a.T @ lam
            return .5 * primal @ primal - lam @ rhs, a @ primal - rhs

        sol = minimize(objective, np.zeros_like(rhs), jac=True, method="L-BFGS-B",
                       bounds=[(0., None)] * len(rhs),
                       options={"ftol":1.e-15,"gtol":1.e-11,"maxiter":500,"maxls":50})
        alpha = sol.x
        candidates = int(sol.nfev)
        if not sol.success or (gram @ alpha < rhs - 2.e-6).any():
            raise RuntimeError(str(sol.message))
    else:
        raise ValueError(method)
    z = a.T @ alpha
    return transform @ z, {"active":int((alpha > 1.e-8).sum()),"evaluations":candidates,
                           "metric_cost":float(z @ z),
                           "max_minimum_margin_residual":float(max(0.,np.max(rhs - a @ z)))}


def run(seed, arm, requested):
    start = CLOCK()
    images, labels, old, support, anchors, held = data()
    ix = np.r_[old, support]
    x, check = features(images[ix], arm, seed)
    mu, sd = x[:len(old)].mean(0), x[:len(old)].std(0)
    sd = np.where(sd > 1.e-7, sd, 1.)
    standardize = lambda a: np.column_stack(((a - mu) / sd, np.ones(len(a))))
    all_x = standardize(x)
    x, xs = all_x[:len(old)], all_x[len(old):]
    parent = ridge(x, labels[old], 9)
    orig_s = xs @ parent
    tparent = CLOCK()
    needed = orig_s.max(1) + .10
    updates, joint, diagnostics = {}, None, {}
    for method in requested:
        tick = CLOCK()
        if method == "joint_ridge":
            joint = ridge(all_x, labels[ix], 10)
            extra = {}
        elif method == "none":
            updates[method] = np.zeros(x.shape[1])
            extra = {}
        else:
            p = problem(x, xs, anchors, needed)
            updates[method], extra = solve(method, p)
        extra["fit_seconds"] = CLOCK() - tick
        diagnostics[method] = extra
    fit_done = CLOCK()
    raw_held, held_check = features(images[held], arm, seed)
    xh = standardize(raw_held)
    original = xh @ parent
    orig_pred = np.argmax(original, 1)
    old_test = labels[held] != 9
    report = {}
    for method in requested:
        if method == "joint_ridge":
            scored, s = xh @ joint, xs @ joint
            drift = np.mean((x @ joint[:,-1])**2)
        else:
            w = updates[method]
            scored, s = np.column_stack((original, xh @ w)), np.column_stack((orig_s, xs @ w))
            drift = np.mean((x @ w)**2)
            if method != "none":
                assert np.max(np.abs(x[anchors] @ w)) < 1.e-9
        pred = np.argmax(scored, axis=1)
        report[method] = dict(**diagnostics[method], support_correct=int((s.argmax(1)==9).sum()),
                    minimum_support_margin=float((s[:,-1]-s[:,:-1].max(1)).min()),
                    old_flips=int((pred[old_test]!=orig_pred[old_test]).sum()),
                    old_correct=int((pred[old_test]==labels[held][old_test]).sum()),
                    novel_correct=int((pred[~old_test]==9).sum()), old_score_drift=float(drift))
    cert = {}
    if "inequality" in updates and "lbfgsb" in updates:
        cert["max_score_difference"] = float(abs(xh @ (updates["inequality"]-updates["lbfgsb"])).max())
        assert cert["max_score_difference"] < 1.e-5
        p = problem(x, xs, anchors, needed)
        rng = np.random.default_rng(72881)
        lam, d = rng.uniform(.12,.33,8),rng.normal(size=8)
        a, rhs = p[1],p[3]
        fn = lambda t: .5 * np.sum((a.T @ t)**2) - rhs @ t
        diff = (fn(lam+1.e-6*d)-fn(lam-1.e-6*d))/2.e-6
        cert["dual_gradient_directional_error"] = float(abs(diff-d @ (a @ (a.T @ lam) - rhs)))
        assert cert["dual_gradient_directional_error"] < 1.e-5
    return dict(seed=seed,arm=arm,support_indices=support.tolist(),old_training=len(old),old_test=int(old_test.sum()),
                new_test=int((~old_test).sum()),old_anchor_indices=old[anchors].tolist(),
                source_array_sha256=hashlib.sha256(images.tobytes()+labels.tobytes()).hexdigest(),
                parent_feature_and_load_seconds=tparent-start,all_edit_seconds=fit_done-tparent,
                held_feature_and_score_seconds=CLOCK()-fit_done,checks=[check,held_check],cert=cert,rows=report)


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int)
    ap.add_argument("--arm",choices=["physical","price_off","lif","pixels"])
    ap.add_argument("--method",choices=METHODS)
    ap.add_argument("--out",type=Path,required=True)
    opt=ap.parse_args()
    seeds=[opt.seed] if opt.seed is not None else [17,41,73]
    arms=[opt.arm] if opt.arm else ["physical","price_off","lif","pixels"]
    methods=[opt.method] if opt.method else METHODS
    rows=[run(s,a,methods) for s in seeds for a in arms if a!="pixels" or s==seeds[0]]
    opt.out.write_text(json.dumps(rows,indent=2,allow_nan=False)+"\n")
