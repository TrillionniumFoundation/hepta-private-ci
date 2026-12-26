"""Service-blind routing plus the normal-equation kernels."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve
from scipy.optimize import linear_sum_assignment

from ..samples import check

D, K, G = 321, 104, 26
REG = 4.


def units(x):
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(norm > 0, norm, 1.)


def embed(peers, targets):
    center = peers[:, :320].mean(axis=0)
    def apply(x):
        z = x[:, :320] - center
        return np.c_[units(z[:, :64]), units(z[:, 64:])]
    return apply(peers), apply(targets)


def distances(x, y):
    return np.maximum(0., (x*x).sum(1)[:, None] + (y*y).sum(1)[None, :] - 2*x@y.T)


def balanced(x, groups=G):
    """Each centroid owns exactly m slots. A transport assignment fills all slots."""
    n = len(x)
    check(n % groups == 0 and 1 <= groups <= n, "capacity")
    m = n // groups
    ix = [int(np.argmax(distances(x, x.mean(axis=0, keepdims=True))))]
    nearest = distances(x, x[ix])[:, 0]
    while len(ix) < groups:
        nearest[ix] = -1.
        pick = int(np.argmax(nearest))
        ix.append(pick)
        nearest = np.minimum(nearest, distances(x, x[[pick]])[:, 0])
    centers = x[ix]
    history, old = [], None
    for _ in range(12):
        cost = distances(centers, x)
        _, perm = linear_sum_assignment(np.repeat(cost, m, axis=0))
        members = np.sort(perm.reshape(groups, m), axis=1)
        centers = x[members].mean(axis=1)
        history.append(float(np.sum((x[members] - centers[:, None])**2)))
        if np.array_equal(old, members):
            break
        old = members
    check(np.max(np.diff(history), initial=0.) < 1e-9, "cluster objective")
    return members, history


def routing(peers, targets, independent):
    x, query = embed(peers, targets)
    members, costs = balanced(x)
    def route(partition):
        centers = x[partition].mean(axis=1)
        return np.argmin(distances(query, centers), axis=1)
    nearest = np.argsort(-(query @ x.T), axis=1, kind="stable")[:, :4]
    return members, route(members), route(independent), nearest, costs


def group_sums(gram, rhs, groups):
    # Accumulate four senders without a large indexed materialization.
    g, b = gram[groups[:, 0]].copy(), rhs[groups[:, 0]].copy()
    for j in range(1, groups.shape[1]):
        g += gram[groups[:, j]]
        b += rhs[groups[:, j]]
    return g, b


def head(g, b, penalty=.5, parent=0.):
    a = g.copy()
    a.flat[::len(g)+1] += penalty
    return solve(a, b + penalty*parent, assume_a="pos", check_finite=False, overwrite_a=True)


def shared_heads(g, b, parent):
    return np.stack([head(x, y, REG, parent) for x, y in zip(g, b, strict=True)])


def local_factors(gram):
    return [cho_factor(g + REG*np.eye(D), check_finite=False) for g in gram]


def finish(factors, rhs, ancestors):
    """Many possible parents, a single local factorization per receiver."""
    values = np.empty_like(ancestors)
    for i, factor in enumerate(factors):
        values[:, i] = cho_solve(factor, (rhs[i] + REG*ancestors[:, i]).T, check_finite=False).T
    return values


def diagnostics(members, matched, labels):
    """Service labels enter only after the partitions are fixed."""
    assigned = labels[members]
    equal = assigned[:, :, None] == assigned[:, None, :]
    purity = equal.sum(axis=2).max(axis=1).mean()/4
    pairs = np.triu(equal, k=1).sum() / (6 * len(members))
    counts = np.bincount(matched, minlength=len(members))
    return dict(purity=float(purity), pairs=float(pairs), active=int((counts > 0).sum()),
                max_receivers=int(counts.max()), shared_receivers=int(counts[counts > 1].sum()))


def cocluster(a, b):
    """Fraction of the six unordered pairs per group that still share a group."""
    location = np.empty(a.size, int)
    location[b] = np.arange(len(b))[:, None]
    labels = location[a]
    return float(np.triu(labels[:, :, None] == labels[:, None, :], k=1).sum() / (6*len(a)))
