"""A minimum norm separating row given equal positive responses. No model imports."""
from itertools import combinations
import numpy as np


def affine(vertices):
    """Unconstrained affine hull projection with barycentric coefficients."""
    delta = vertices[1:] - vertices[0]
    rest = np.linalg.lstsq(delta.T, -vertices[0], rcond=None)[0]
    return np.r_[1.-rest.sum(),rest]


def projection(points):
    g = np.array(points, np.float64)
    if g.ndim != 2 or not g.size or not np.isfinite(g).all():
        raise ValueError("nonempty finite matrix required")
    face = [int(np.argmin(np.einsum('ij,ij->i',g,g)))]
    weights = np.ones(1)
    changes = 0
    while changes < 256:
        q = weights @ g[face]
        products = g @ q
        entering = int(products.argmin())
        gap = float(q@q-products[entering])
        if gap <= 1e-10*max(1.,float(q@q)):
            coeff = np.zeros(len(g))
            coeff[face] = weights
            if min(weights) < -1e-12 or abs(weights.sum()-1.) > 1e-10:
                raise ArithmeticError("invalid simplex")
            return q, coeff, changes
        if entering in face:
            raise ArithmeticError("unresolved face")
        face.append(entering)
        weights = np.r_[weights,0.]
        changes += 1
        while True:
            proposal = affine(g[face])
            if min(proposal) >= -1e-12:
                weights = proposal.clip(min=0.)
                weights /= weights.sum()
                break
            negative = proposal < 0.
            t = np.min(weights[negative]/(weights[negative]-proposal[negative]))
            weights += t*(proposal-weights)
            keep = weights > 1e-12
            if keep.all() or not keep.any():
                raise ArithmeticError("boundary step failed")
            changes += int((~keep).sum())
            face = [f for f,k in zip(face,keep) if k]
            weights = weights[keep]
            weights /= weights.sum()
    raise ArithmeticError("face budget exhausted")


def exhaustive(points):
    if not 0 < len(points) <= 10:
        raise ValueError("small reference only")
    candidates = []
    for k in range(1, len(points)+1):
        for face in combinations(range(len(points)), k):
            v = points[list(face)]
            p = affine(v)
            if min(p) >= -1e-10:
                candidates.append(p@v)
    return min(candidates, key=lambda q: q@q)


def make_row(raw, gain, bias, d):
    raw, gain, bias = [np.asarray(o, dtype=np.float64) for o in (raw, gain, bias)]
    if (len(raw) < 5 or np.any(gain == 0) or d <= 0 or
            not all(np.isfinite(z).all() for z in (raw,gain,bias))):
        raise ValueError("invalid normalization or sample")
    x = (raw-bias)/gain
    mean = x[:4].mean(axis=0)
    span = (x[1:4]-x[0]).T
    g = mean-x[4:]
    g -= (span @ np.linalg.lstsq(span, g.T, rcond=None)[0]).T
    q, coeff, changes = projection(g)
    sq = float(q@q)
    if sq < 1e-14:
        raise ArithmeticError("hull touches origin")
    w = (8+d)*q/sq
    row = np.r_[w/gain, 8-mean@w-bias@(w/gain)]
    response = raw@row[:-1]+row[-1]
    cert = dict(changes=changes, active=int((coeff>1e-12).sum()),
                projected_gap=float(sq-min(g@q)), squared_norm=sq,
                sum_error=float(abs(coeff.sum()-1)), minimum=float(min(coeff)),
                normal_norm=float(np.linalg.norm(w)), raw_norm=float(np.linalg.norm(row[:-1])),
                positive_error=float(max(abs(response[:4]-8))),
                worst_negative=float(max(response[4:])), intercept=float(row[-1]),
                weights=coeff.tolist())
    if (cert["positive_error"] > 1e-5 or cert["worst_negative"] > -d+1e-5 or
            not np.isfinite(row).all()):
        raise ArithmeticError("uncertified row")
    return row, cert
