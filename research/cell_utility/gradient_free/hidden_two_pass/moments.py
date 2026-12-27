"""All functions in this module take aggregated inputs only."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import ndtr

from .. import g1
from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p

METHODS = ("zero", "normal", "random", "linear")
BOTH = METHODS[:2]
ARMS = tuple(k+"_"+suffix for k in METHODS for suffix in ("rebuild", "delta"))


def unpack(name):
    method, how = name.split("_")
    if method not in METHODS or how not in ("rebuild", "delta"):
        raise ValueError("algorithm")
    return method, how == "delta"


def random_hidden(seed):
    return g1.init(np.empty((0, w.D)), np.empty((0, w.K)), seed)[1]


def codebook(seed):
    label = np.repeat(np.arange(10), 3)
    sign = np.full((30, 48), -1.)
    sign[np.arange(30), label] = 1.
    sign[:, 10:40] = np.where(label[:, None] == label[None, :], np.eye(30), -1.)
    sign[:, 40:] = a.public_signs(seed)[label]
    return sign


def estimates(gram, sums):
    counts = sums[-1]
    if ((counts < 0).any() or not np.array_equal(counts, np.round(counts))
            or gram[-1, -1] != counts.sum() or counts.sum() == 0):
        raise ValueError("invalid support")
    means = sums.T/np.maximum(counts[:, None], 1.)
    cov = (gram-sums @ means)/counts.sum()
    cov = (cov+cov.T)*.5
    cov[:, -1] = cov[-1] = 0.
    return counts, means, cov


def truncated(sums, counts, means, cov, sign, directions):
    # For T = s max(1,sZ), integrate the affine and constant regions separately.
    location = means @ directions
    cross = cov @ directions
    variance = np.sum(cross*directions, axis=0)
    if variance.min() < -1e-10:
        raise ArithmeticError("invalid projected variance")
    sd = np.sqrt(np.maximum(variance, 0.))
    gap = 1.-sign*location
    a = gap/np.where(sd > 0., sd, 1.)
    prob = np.where(sd > 0., ndtr(a), gap > 0.)
    prob = np.where(sign == 0, 0., prob)
    density = np.exp(-.5*a*a)/np.sqrt(2*np.pi)
    expected = location+sign*(gap*prob+sd*density)
    return sums @ expected+cross*(counts @ (1.-prob))


def path(gram, sums, seed, normal):
    signs = codebook(seed)
    factor = cho_factor(gram+np.eye(w.D), lower=True)
    rhs = sums @ signs
    coeff = estimates(gram, sums)
    for step in range(49 if normal else 1):
        b = cho_solve(factor, rhs)
        yield step, b
        if step < 48 and normal:
            rhs = truncated(sums, *coeff, signs, b)


def hidden(first, method, seed):
    gram = server.unpack_upper(first[:server.TRI_X], w.D)
    sums = first[server.TRI_X:].reshape(w.D, 30)
    return np.stack([v for t, v in path(gram, sums, seed, method == "normal") if t in p.ROUNDS])


def readout(pair, d):
    cut = d*(d+1)//2
    gram = server.unpack_upper(pair[:cut], d)
    rhs = pair[cut:].reshape(d, w.K)
    head = np.linalg.solve(gram+np.eye(d), rhs)
    return head, float(np.sum(rhs*head))


def finish(method, seed, n, values, directions=None):
    if method not in BOTH:
        linear = method == "linear"
        model, profiled = readout(values, w.D if linear else w.H+1)
        params = (model,) if linear else (random_hidden(seed), model)
        extra = 0. if linear else np.sum(params[0]**2)
        return params, dict(loss=float((n-profiled+extra)/(2*n)))
    values = values.reshape(len(directions), len(p.SCALES), server.PAIR)
    losses, best = [], np.inf
    for i, direction in enumerate(directions):
        for j, alpha in enumerate(p.SCALES):
            head, profiled = readout(values[i, j], w.H+1)
            adjusted = direction*alpha
            loss = float((n-profiled+np.sum(adjusted**2))/(2*n))
            if not np.isfinite(loss):
                raise ArithmeticError("nonfinite profiled objective")
            losses.append(loss)
            if loss < best:
                best, selected, model = loss, [p.ROUNDS[i], alpha], (adjusted, head)
    return model, dict(loss=best, selected=selected, candidates=losses)
