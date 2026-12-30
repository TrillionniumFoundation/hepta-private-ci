"""Single-model, parameter-only prior correction for a ReLU softmax MLP.

No access to examples, statistics of activations, sibling models or task labels.
A,b are hidden parameters, W,c are the output parameters, all in row order.
"""
import numpy as np


def _relative(v):
    return v / v.mean()


def _channels(A, b, W):
    # Remove inactive on [0,1]^d and input-independent channels. Constant
    # channels affect the intercept but never an input derivative.
    live = (b + np.maximum(0., A).sum(1) > 0.) & (np.linalg.norm(A, axis=1) > 0.)
    vectors = np.column_stack((A[live], b[live]))
    if not len(vectors):
        return None
    scales = np.linalg.norm(vectors, axis=1)
    unit = vectors / scales[:, None]
    # Collapse positive-ray clones before assigning a vote per channel.
    representative, idx = np.unique(unit.round(12), axis=0,
                                    return_index=True, return_inverse=True)[1:]
    combined = np.zeros((len(representative), len(W)), dtype=float)
    np.add.at(combined, idx.ravel(), W[:, live].T * scales[:, None])
    return unit[representative, :-1], combined.T


def geometry(A, b, W, c):
    """Return relative affine heights, relative positive mass and logit scale."""
    A, b, W, c = [np.asarray(x, dtype=float) for x in (A, b, W, c)]
    if (A.ndim != 2 or W.ndim != 2 or A.shape[0] != W.shape[1]
            or b.shape != (len(A),) or c.shape != (len(W),) or len(W) < 3):
        raise ValueError('invalid matrix shapes')
    if not all(np.isfinite(x).all() for x in (A, b, W, c)):
        raise ValueError('invalid parameters')
    channels = _channels(A, b, W - W.mean(axis=0))
    if channels is None:
        return None
    U, V = channels
    G = V @ U
    singular = np.linalg.svd(G, compute_uv=False)
    if np.sum(singular > singular[0] * 1.e-7) != len(W) - 1:
        return None
    heights = 1. / np.linalg.norm(np.linalg.pinv(G, rcond=1.e-7), axis=0)
    norm = np.linalg.norm(V, axis=0)
    active = norm > norm.max() * 1.e-10
    mass = np.maximum(0., V[:, active] / norm[active]).sum(1)
    if mass.min() <= 0.:
        return None
    return _relative(heights), _relative(mass), float(np.linalg.norm(G, axis=1).mean())


def plan(measurement, mixing=.30, gate=True):
    """A bias edit is the tuple (row, intercept increment). -1 means abstain."""
    if measurement is None:
        return -1, 0.
    height, mass, scale = measurement
    rank = height ** (1. - mixing) * mass ** mixing
    k, other = np.argsort(rank)[:2]
    gap = rank[k] / rank[other]
    if gate and (rank[k] >= .72 or gap >= .86):
        return -1, 0.
    signal = min(np.log(.80 / rank[k]), -np.log(gap))
    delta = scale * min(.46, .75 * max(.10, signal))
    return int(k), float(delta)


def edit(A, b, W, c):
    """Return a new bias vector. Never change source tensors in place."""
    row, delta = plan(geometry(A, b, W, c))
    out = np.array(c, dtype=float, copy=True)
    if row >= 0:
        out[row] += delta
    return out
