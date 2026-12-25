"""Solve the terminal decision in a convex cell indexed by the shared MAP code."""
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax
from model import train, losses, ETA, PRICE, WIDTH, utility, predict
from terminal import log_prior, entropy_costs, optimize, coherent
from trial import source, draw

MARGIN = 1e-4
RATIO = 1.0002


def text_response(x, token):
    """Cross-entropy minimizer with a ratio floor for the selected token."""
    prob = x.reshape(-1, 8)
    key = token.ravel()
    idx = np.arange(len(key))
    pooled = np.zeros_like(prob, dtype=bool)
    pooled[idx, key] = True
    for _ in range(8):
        level = (prob*pooled).sum(1)/(RATIO + pooled.sum(1)-1)
        best = np.where(pooled, -1., prob).max(1)
        expand = (~pooled) & (prob == best[:, None]) & (prob > level[:, None])
        if not expand.any():
            break
        pooled |= expand
    out = np.where(pooled, level[:, None], prob)
    out[idx, key] *= RATIO
    return out.reshape(x.shape)


def project(x, c, code, low):
    """Euclidean projection with box constraints. Return also a dual lower bound."""
    s = c[code]
    d = c-s
    ids = np.arange(len(c)) != code
    length = np.linalg.norm(d[ids], axis=1)
    if np.any(length < 1e-9):
        raise ValueError("nonidentifiable code")
    A = d[ids]/length[:, None]
    slack = .5*(1-MARGIN)*length
    b = A@s + slack
    if (A@x <= b).all() and (x >= low).all() and (x <= 1).all():
        return x, 0.

    def objective(lam):
        normal = lam @ A
        z = np.clip(x-normal, low, 1.)
        return float(-.5*np.sum((z-x)**2) - normal@z + b@lam), b-A@z

    fit = minimize(objective, np.zeros(len(b)), jac=True, method="L-BFGS-B",
                   bounds=[(0., None)]*len(b),
                   options={"gtol":1e-12, "ftol":1e-15, "maxiter":500})
    # Polish the estimated active faces when the box itself is inactive.
    # Drop negative multipliers, then check every original constraint.
    # If this support fails, retain the original dual candidate and gap test.
    active = fit.x > 0
    for _ in range(len(b)):
        if not active.any():
            break
        B = A[active]
        coeff = np.linalg.lstsq(B@B.T, B@x-b[active], rcond=1e-12)[0]
        if coeff.min() < 0:
            active[np.flatnonzero(active)[coeff.argmin()]] = False
            continue
        u = x - coeff@B
        if (u >= low).all() and (u <= 1.).all() and (A@u <= b+1e-13).all():
            fit.x[:] = 0.
            fit.x[active] = coeff
        break
    w = np.clip(x-fit.x@A, low, 1.)
    z = w
    # Move to a known strict center for residual primal infeasibility.
    factor = max(1., np.max((A@(z-s))/slack))
    z = s + (z-s)/factor
    gap = (np.sum((z-w)**2) + 2*(z-w)@(w-x+fit.x@A)
           + 2*fit.x@(b-A@z))
    if gap < -1e-10 or (A@z > b+1e-10).any():
        raise ArithmeticError("invalid projection")
    return z, max(0., float(gap))


def response(q, centers, code):
    """Best response to a common adversarial law. Bound the remaining projection error."""
    actions = [q@c for c in centers]
    token = centers[0][code].reshape(-1, 4, 8).argmax(-1)
    actions[0] = text_response(actions[0], token)
    gap = np.zeros(len(q))
    for m in (1, 2, 3):
        table, x = centers[m], actions[m]
        denom = WIDTH[m]*(1 if m == 1 else .25)
        d = table[None] - table[code, None]
        normal = np.einsum("ijk,ik->ij", d, x-table[code])
        upper = .5*(1-MARGIN)*np.einsum("ijk,ijk->ij", d, d)
        for i in np.flatnonzero((normal > upper).any(1)):
            x[i], g = project(x[i], table, code[i], -1 if m == 1 else 0)
            gap[i] += g/(4*denom)
    return actions, gap


def solve(prob, centers, tol=1e-9, code=None):
    """One convex problem for the posterior mode, with an a posteriori error bound."""
    if code is None:
        code = prob.argmax(1)
    lp = log_prior(prob)
    actions, _ = response(prob, centers, code)
    for i in range(100):
        old = losses(actions, centers).mean(1)
        q = softmax(lp + ETA*old, axis=1)
        target, error = response(q, centers, code)
        gap = (q*(old-losses(target, centers).mean(1))).sum(1) + error
        if not np.isfinite(gap).all() or gap.min() < -1e-10:
            raise ArithmeticError(f"invalid duality gap {gap.min()}")
        if gap.max() < tol:
            return actions, np.maximum(gap, 0.), i+1
        actions = [.5*(a+b) for a, b in zip(actions, target, strict=True)]
    raise ArithmeticError(f"insufficient convergence {gap.max()}")


def experiment():
    tables = source()
    model = train(*draw(tables, 764414, 4096, False, False))
    centers = model[1]
    np.testing.assert_allclose(centers[0], (tables[0]+1e-6)/(1+8e-6), atol=1e-13)
    for table in centers[1:]:
        if np.min(np.linalg.norm(table[:, None]-table, axis=-1)+np.eye(64)) < 1e-9:
            raise ValueError("ambiguous head")
    out = {}
    for i, name in enumerate(["seen", "excluded", "seen_stress", "excluded_stress"]):
        inputs, _, ids = draw(tables, 764415+i, 1024, i%2, i>=2)
        threshold = np.expm1(-ETA*(1-PRICE))/np.expm1(-ETA)
        p, _ = predict(inputs, model, ((0, 1, 3, 2), threshold))
        new, gap, steps = solve(p, centers)
        relax, _, _ = optimize(p, centers)
        clipped, _ = coherent(p, centers, relax)
        cond = entropy_costs(p, losses(new, centers))
        change = cond - entropy_costs(p, losses(clipped, centers))
        excess = cond - entropy_costs(p, losses(relax, centers))
        score = losses(new, tables)
        recovered = score.argmin(-1)
        np.testing.assert_array_equal(recovered, np.repeat(p.argmax(1)[:, None], 4, axis=1))
        L = score.mean(1)[np.arange(len(ids)), ids]
        out[name] = dict(gap=float(gap.max()), steps=steps, exact=int((recovered[:,0]==ids).sum()),
                         coherent=len(p), risk=float(np.log(np.mean(np.exp(ETA*L)))/ETA),
                         old_utility=float(np.mean(utility(score)[np.arange(len(ids)), ids])),
                         conditional_minus_line=float(change.mean()),
                         conditional_minus_relaxation=float(excess.mean()))
    return out


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, allow_nan=False))
