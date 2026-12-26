"""Exact upper bounds on action-specific errors using only local inverse quadratics."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

from laplace import D, describe, require
from wire_codec import F, STEP, certificate

S = 1 << 26
DEN = 4*S*S


def local_matrix(gram):
    # In the experiment, Gram is explicitly constructed from binary rows.
    require(gram.shape == (D, D) and gram.dtype == np.int64
            and ((gram >= 0) & (gram <= 65536)).all(), "binary integer Gram")
    return gram+4*np.eye(D, dtype=np.int64)


def leverage(gram, x):
    """Return an integer upper numerator for x^T (Gram+4I)^-1 x with denominator DEN."""
    a = local_matrix(gram)
    require(x.ndim == 2 and x.shape[1] == D and x.dtype == np.int64 and np.isin(x, (0, 1)).all(),
            "binary visible row")
    z = np.rint(S*cho_solve(cho_factor(a.astype(float)), x.T)).T
    require(np.abs(z).max() <= 1 << 25, "witness bound")
    u = z.astype(np.int64)
    v = S*x
    e = u@a-v
    require(abs(e).max() <= 1 << 23, "integer residual")
    # The residual upper bound is 4 u^T(v-e) + e^T e, v=Sx, e=Au-v.
    num = (4*u*(v-e)+e*e).sum(1)
    require((num >= 0).all(), "quadratic")
    return num


def pair_upper(gram, residual):
    """Upper numerator for each residual column contrast. Common denominator 4."""
    a = local_matrix(gram)
    require(residual.dtype == np.int64 and residual.shape[0] == D, "residual")
    w = np.rint(cho_solve(cho_factor(a.astype(float)), residual.astype(float)))
    require(np.isfinite(w).all(), "witness")
    # The solve is only a proposed witness. All checks use Python integer products.
    u = w.astype(object)
    for index in np.ndindex(u.shape):
        u[index] = int(u[index])
    r = residual.astype(object)
    e = a.astype(object)@u-r
    normal = 4*u.T@(r-e)+e.T@e
    diag = normal.diagonal()
    num = diag[:, None]+diag[None, :]-normal-normal.T
    require((num >= 0).all() and (num.diagonal() == 0).all(), "pair quadratic")
    return num


def partition(raw, code, mu, weights):
    q, r2 = certificate(raw, code, mu, weights)
    t = np.rint(weights*F).astype(np.int64)
    ids = tuple(sorted(raw))
    pairs, degrees = describe(code, ids)
    bank = []
    for h, i in enumerate(ids):
        g, b = raw[i]
        r = g@t[h]+(4+mu*degrees[h])*t[h]-F*b
        for a, c in pairs:
            if i in (a, c):
                r -= mu*t[ids.index(a+c-i)]
        bank.append(pair_upper(g, r))
    return q, t, r2, sum(int(v.max()) for v in bank), sum(bank)


def check(x, q, t, r2, blanket, pairs, lev, reference):
    classes = q.shape[1]
    logits, finely = x@q, x@t
    chosen = logits.argmax(1)
    expected = (x@reference).argmax(1)
    k = x.sum(1)
    hi = np.partition(logits, -2, axis=1)[:, -2:]
    gap = hi[:, -1]-hi[:, 0]
    simple = np.array([g > 2*p and (int(g-2*p)*2*STEP)**2 > int(p)*r2
                       for g, p in zip(gap, k)])
    common, paired = simple.copy(), simple.copy()
    for i in np.flatnonzero(~simple):
        y, width, h = chosen[i], int(k[i]), int(lev[i])
        one = two = True
        for j in range(classes):
            if y == j:
                continue
            m = int(logits[i, y]-logits[i, j])
            if m > 2*width and ((m-2*width)*2*STEP)**2 > width*r2:
                continue
            slack = int(finely[i, y]-finely[i, j])-width*STEP
            scaled = slack**2*(4*DEN)
            one &= slack > 0 and scaled > h*blanket
            two &= slack > 0 and scaled > h*int(pairs[y, j])
        common[i], paired[i] = one, two
    require((simple <= common).all() and (common <= paired).all(), "nesting")
    require(not (paired & (chosen != expected)).any(), "inconsistent certificate")
    return dict(actions=len(x), changed=int((chosen != expected).sum()), coarse=int(simple.sum()),
                blanket=int(common.sum()), paired=int(paired.sum()))
