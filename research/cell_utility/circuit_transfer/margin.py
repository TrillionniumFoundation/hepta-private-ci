"""Exact first-argmax preservation under bounded fixed-point logit mixing."""
from fractions import Fraction as Q

import numpy as np

from hidden_edit import RIDGE, features, scores
from teachers import prefix, require

T = 1 << 16
LIMIT = 8*prefix.Q
SOFT = (Q(1, 16), Q(1), Q(16))


def checked(a):
    require(isinstance(a, np.ndarray) and a.ndim == 2 and a.dtype == np.int64
            and len(a) and 1 < a.shape[1] <= 16 and ((a >= -LIMIT) & (a <= LIMIT)).all(),
            "fixed-point logits")


def quantized(net, x):
    raw = scores(x, net)
    require(np.isfinite(raw).all() and np.abs(raw).max() <= 8, "logits out of range")
    out = np.rint(raw*prefix.Q).astype(np.int64)
    checked(out)
    return out


def predict(a, b, k, total=T):
    checked(a)
    checked(b)
    require(type(total) is int and 1 <= total <= T and type(k) is int and 0 <= k <= total
            and a.shape == b.shape, "mix")
    return ((total-k)*a+k*b).argmax(axis=1)


def cap(a, b, total=T):
    checked(a)
    checked(b)
    require(type(total) is int and 1 <= total <= T and a.shape == b.shape, "profile")
    ref = a.argmax(axis=1)
    winner = ref[:, None]
    d0 = np.take_along_axis(a, winner, axis=1)-a
    d1 = np.take_along_axis(b, winner, axis=1)-b
    lower_id = np.arange(a.shape[1]) < winner
    need = d0*total-lower_id.astype(np.int64)
    require((need >= 0).all(), "initial margin")
    rate = d0-d1
    use = rate > 0
    best = int(np.min(need[use]//rate[use], initial=total))
    require(np.array_equal(predict(a, b, best, total), ref), "preservation check")
    if best < total:
        require(np.any(predict(a, b, best+1, total) != ref), "non-maximal")
    return best


def keys(x):
    require(x.ndim == 2 and x.shape[1] == 65 and (x[:, -1] == 1).all() and np.isin(x, (0, 1)).all(),
            "key shape")
    packed = np.packbits(x[:, :-1].astype(np.uint8), bitorder="little", axis=1)
    return np.ascontiguousarray(packed).view("<u8").ravel()


def routed(a, b, seen, owner, k, k8):
    require(owner is None or type(owner) is bool, "owner status")
    require(seen.shape == (len(a),) and seen.dtype == bool, "state table")
    old, new = predict(a, b, 0), predict(a, b, T)
    return dict(parent=old, unrestricted=new, capped=predict(a, b, k),
                eight=predict(a, b, k8), novel=np.where(seen, old, new),
                known=new if owner is True else old, unknown=old)


def gentle(x, y, anchor, parent, weight):
    require(weight in SOFT, "preservation weight")
    u, v = parent
    h, g = features(x, u), features(anchor, u)
    old_stat = g.T@g
    normal = h.T@h+RIDGE*np.eye(len(v))+float(weight)*old_stat
    rhs = h.T@(y-h@v)
    change = np.linalg.solve(normal, rhs)
    require(abs(normal@change-rhs).max() < 1e-7, "readout residual")
    return (u.copy(), v+change), float(np.square(g@change).sum()), old_stat.nbytes
