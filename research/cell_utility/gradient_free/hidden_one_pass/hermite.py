"""Approximated conditional tanh moments from aggregate first and second moments only."""
from functools import lru_cache

import numpy as np
from scipy.special import roots_hermitenorm

from ..hidden_fit import projection as p
from ..hidden_federated import server, wire as w
from ..hidden_two_pass import moments

CONFIG = {"hermite": (12, 64), "diag": (0, 64), "fine": (32, 128)}
ARMS = ("hermite_rebuild", "hermite_delta", "diag_delta", "fine_delta", "normal_delta",
        "linear_delta", "sync_bp", "local_bp")
BP = ARMS[-2:]


@lru_cache(maxsize=8)
def quadrature(degree, nodes):
    if degree < 0 or nodes <= degree:
        raise ValueError("invalid degree")
    values, weights = roots_hermitenorm(nodes)
    weights /= np.sqrt(2*np.pi)
    basis = [np.ones(nodes)]
    if degree:
        basis.append(values.copy())
    for k in range(2, degree+1):
        basis.append((values*basis[-1]-np.sqrt(k-1)*basis[-2])/np.sqrt(k))
    return values, weights, (np.stack(basis)*weights).T.copy()


def geometry(cov, b):
    cross = b.T @ cov @ b
    cross = .5*(cross+cross.T)
    var = np.diag(cross)
    if var.min() < -1e-10:
        raise ValueError("invalid covariance")
    sd = np.sqrt(np.maximum(var, 0.))
    safe = np.where(sd > 0., sd, 1.)
    rho = cross/np.outer(safe, safe)
    rho[sd == 0., :] = 0.
    rho[:, sd == 0.] = 0.
    np.fill_diagonal(rho, 1.)
    if np.abs(rho).max() > 1.+1e-8:
        raise ValueError("bad correlation")
    return sd, rho


def moments_at(groups, b, degree, nodes):
    counts, means, cov = groups
    sd, rho = geometry(cov, b)
    points, weights, basis = quadrature(degree, nodes)
    location = means @ b
    curve = np.tanh(location[..., None]+np.outer(sd, points)[None, :, :])
    coeff = curve @ basis
    n = counts.sum()
    work = coeff*np.sqrt(counts[:, None, None])
    gram = np.zeros_like(rho)
    power = np.ones_like(rho)
    for k in range(degree+1):
        u = np.ascontiguousarray(work[:, :, k])
        gram += (u.T @ u)*power
        power *= rho
    diagonal = counts @ ((curve*curve) @ weights)
    remainder = np.maximum(diagonal-np.diag(gram), 0.)
    gram[np.diag_indices_from(gram)] += remainder
    mean = coeff[:, :, 0]
    value = np.empty((w.H+1, w.H+1))
    value[:-1, :-1] = gram
    value[:-1, -1] = value[-1, :-1] = counts @ mean
    value[-1, -1] = n
    rhs = (np.column_stack((mean, np.ones(len(counts))))*counts[:, None]).reshape(w.K, 3, -1).sum(axis=1).T
    # Analytic trace upper bound for exact integrals, independent of finite quadrature.
    bound = n*float(np.minimum(1., sd**2/(degree+1)).sum())
    return value, rhs, dict(remainder=float(remainder.sum()), analytic=bound)


def fit(stat, seed, degree, nodes):
    gram = server.unpack_upper(stat[:server.TRI_X], w.D)
    sums = stat[server.TRI_X:].reshape(w.D, 30)
    groups = moments.estimates(gram, sums)
    n = float(groups[0].sum())
    candidates, best = [], np.inf
    for step, b in moments.path(gram, sums, seed, True):
        if step not in p.ROUNDS:
            continue
        for scale in p.SCALES:
            hidden = scale*b
            z, rhs, diagnostics = moments_at(groups, hidden, degree, nodes)
            head = np.linalg.solve(z+np.eye(w.H+1), rhs)
            loss = float((n-np.sum(head*rhs)+np.sum(hidden**2))/(2*n))
            if not np.isfinite(loss):
                raise ArithmeticError("bad candidate")
            if loss < best:
                best, answer, chosen = loss, (hidden, head), [step, scale]
            candidates.append(loss)
    return answer, dict(loss=best, selected=chosen, candidates=candidates)
