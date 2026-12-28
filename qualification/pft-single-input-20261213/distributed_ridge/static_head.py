"""Direct and iterative solutions of the same frozen-feature ridge problem."""

import time

import numpy as np


def project(x, basis):
    return x - (x @ basis.T) @ basis


def problem(observed, rank, rho, basis_all=None):
    h = observed["hidden"].astype(np.float64)
    negative = observed["negative_hidden"].astype(np.float64)
    if basis_all is None:
        _, _, basis_all = np.linalg.svd(observed["nuisance"], full_matrices=False)
    basis = basis_all[:rank].copy()
    x = project(np.vstack([h, negative]), basis)
    classes = np.unique(observed["labels"])
    target = np.zeros((len(x), len(classes)))
    target[np.arange(len(h)), np.searchsorted(classes, observed["labels"])] = observed["gaps"]
    alpha = float(rho * np.sum(x*x) / len(x))
    if not np.isfinite(alpha) or alpha <= 0:
        raise ValueError("Ridge regularizer must be finite and positive")
    return x, target, alpha, basis, classes


def residual(x, target, alpha, weights):
    rhs = x.T @ target
    r = x.T @ (x @ weights - target) + alpha * weights
    return float(np.linalg.norm(r) / max(np.linalg.norm(rhs), np.finfo(float).tiny))


def objective(x, target, alpha, weights):
    error = x @ weights - target
    return float((np.sum(error*error) + alpha*np.sum(weights*weights))/2)


def direct(x, target, alpha):
    gram = x @ x.T
    gram.flat[::len(gram)+1] += alpha
    cholesky = np.linalg.cholesky(gram)
    dual = np.linalg.solve(cholesky.T, np.linalg.solve(cholesky, target))
    return x.T @ dual


def conjugate_gradient(x, target, alpha, tolerance=1e-8, maximum=4096):
    """Independent per-column CG with true-residual verification at convergence.

    The final acceptance check always uses the true gradient, not only the
    recursively updated residual. Zero RHS columns have the exact zero solution.
    """
    rhs = x.T @ target
    weights = np.zeros_like(rhs)
    r = rhs.copy()
    p = r.copy()
    rr = np.sum(r*r, axis=0)
    denominator = np.maximum(np.linalg.norm(rhs, axis=0), np.finfo(float).tiny)
    converged = rr == 0
    iterations = 0
    for iterations in range(1, maximum+1):
        ap = x.T @ (x @ p) + alpha*p
        pap = np.sum(p*ap, axis=0)
        active = ~converged
        if not active.any():
            break
        if (pap[active] <= 0).any() or not np.isfinite(pap).all():
            raise ArithmeticError("CG lost positive definiteness or finiteness")
        step = np.divide(rr, pap, out=np.zeros_like(rr), where=active)
        weights += p*step
        r -= ap*step
        next_rr = np.sum(r*r, axis=0)
        apparent = np.sqrt(next_rr)/denominator <= tolerance
        beta = np.divide(next_rr, rr, out=np.zeros_like(rr), where=active)
        p = r + p*beta
        if np.any(apparent & active):
            true_r = rhs - (x.T @ (x @ weights) + alpha*weights)
            confirmed = np.linalg.norm(true_r,axis=0)/denominator <= tolerance
            # Preserve conjugacy of unrelated columns. A nearly converged RHS
            # must not restart every other independent system.
            retry = apparent & active & ~confirmed
            r[:,retry] = true_r[:,retry]
            p[:,retry] = true_r[:,retry]
            next_rr[retry] = np.sum(true_r[:,retry]**2,axis=0)
            converged |= apparent & confirmed
        p[:, converged] = 0
        rr = next_rr
        if converged.all():
            break
    return weights, dict(iterations=iterations,
                         relative_residual=residual(x,target,alpha,weights),
                         converged=bool(converged.all()))


def compare_solvers(x, target, alpha, repeats=15):
    rng = np.random.default_rng(20261214)
    rows = []
    for block in range(repeats):
        order = list(rng.permutation(["direct", "cg"]))
        times = {}
        for name in order:
            begin = time.perf_counter()
            if name == "direct":
                d = direct(x,target,alpha)
            else:
                c, status = conjugate_gradient(x,target,alpha)
            times[name] = time.perf_counter()-begin
        rows.append(dict(block=block, order=order, seconds=times,
                         cg=status, direct_residual=residual(x,target,alpha,d),
                         direct_objective=objective(x,target,alpha,d),
                         cg_objective=objective(x,target,alpha,c),
                         relative_parameter_error=float(np.linalg.norm(c-d)/np.linalg.norm(d))))
    return d, c, dict(repeats=repeats, blocks=rows,
                     direct_median_seconds=float(np.median([r["seconds"]["direct"] for r in rows])),
                     cg_median_seconds=float(np.median([r["seconds"]["cg"] for r in rows])),
                     median_paired_ratio=float(np.median([r["seconds"]["cg"]/r["seconds"]["direct"] for r in rows])),
                     all_common_residual_passed=all(r["cg"]["converged"] and r["cg"]["relative_residual"] <= 1e-8 and r["direct_residual"] <= 1e-8 for r in rows))
