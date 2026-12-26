"""Exact signed-permutation matching for the archived one-hidden-layer tanh head."""
from copy import deepcopy
import json
import numpy as np


def arrays(net):
    if set(net) != {"w1", "w2", "b1", "b2"}:
        raise ValueError("unexpected head")
    a, b, q, c = (np.asarray(net[k], dtype=np.float64) for k in ("w1", "b1", "w2", "b2"))
    if (a.ndim != 2 or b.shape != (len(a),) or q.ndim != 2 or q.shape[1] != len(a)
            or c.shape != (len(q),) or not all(np.isfinite(x).all() for x in (a,b,q,c))):
        raise ValueError("invalid shape or nonfinite parameter")
    return a, b, q, c


def validate(n, perm, signs):
    p, s = np.asarray(perm), np.asarray(signs)
    if (p.dtype.kind not in "iu" or p.shape != (n,) or not np.array_equal(np.sort(p), np.arange(n))
            or s.shape != (n,) or s.dtype.kind not in "ifu" or not np.isin(s,[-1,1]).all()):
        raise ValueError("not a signed permutation")
    return p, s


def transform(net, perm, signs):
    a, b, q, c = arrays(net)
    p, s = validate(len(a), perm, signs)
    return dict(w1=(a[p]*s[:,None]).tolist(), b1=(b[p]*s).tolist(),
                w2=(q[:,p]*s).tolist(), b2=c.tolist())


def recover(source, target):
    a, b, q, c = arrays(source)
    x, y, z, d = arrays(target)
    if a.shape != x.shape or q.shape != z.shape or not np.array_equal(c,d):
        raise ValueError("incompatible head")
    left, right = np.c_[a,b], np.c_[x,y]
    pos = np.all(right[:,None,:] == left[None,:,:],axis=2)
    neg = np.all(right[:,None,:] == -left[None,:,:],axis=2)
    hits = pos.astype(int)+neg.astype(int)
    if np.any(hits.sum(0)!=1) or np.any(hits.sum(1)!=1):
        raise ValueError("incompatible or ambiguous incoming rows")
    perm = np.argmax(hits,axis=1)
    signs = np.where(pos[np.arange(len(perm)),perm], 1, -1)
    if not np.array_equal(q[:,perm]*signs, z):
        raise ValueError("outgoing rows are not equivariant")
    return perm, signs


def recover_parent(source, target):
    def metadata(model):
        return json.dumps({k:v for k,v in model.items() if k!="network"},
                          sort_keys=True, allow_nan=False, separators=(",",":"))
    if metadata(source) != metadata(target):
        raise ValueError("domain or non-network metadata changed")
    return recover(source["network"], target["network"])


def transport(delta, perm, signs):
    delta = np.asarray(delta, dtype=np.float64)
    if delta.ndim != 2 or not np.isfinite(delta).all():
        raise ValueError("invalid update")
    p,s = validate(delta.shape[1]-1, perm, signs)
    return np.c_[delta[:,p]*s, delta[:,-1]]


def head(net):
    _,_,w,b = arrays(net)
    return np.c_[w,b][:3]


def changed(source, target):
    return sum(int(np.count_nonzero(a != b)) for a,b in zip(arrays(source), arrays(target)))


def probes(model, perm, signs):
    """Reject interventions that do not preserve the tanh circuit."""
    changed_inputs = deepcopy(model)
    equiv = transform(model["network"],perm,signs)
    changed_inputs["network"]["w1"] = equiv["w1"]
    changed_outputs = deepcopy(model)
    changed_outputs["network"]["w2"] = equiv["w2"]
    scale = deepcopy(model)
    scale["network"]["w1"][0] = [2*x for x in scale["network"]["w1"][0]]
    scale["network"]["b1"][0] *= 2
    for row in scale["network"]["w2"]:
        row[0] /= 2
    bit = deepcopy(model)
    x = bit["network"]["w1"][0]
    j = int(np.argmax(np.abs(x)))
    x[j] = float(np.nextafter(x[j], np.inf))
    for name, item in [("input_only",changed_inputs), ("output_only",changed_outputs),
                       ("tanh_scale",scale), ("one_ulp",bit)]:
        try:
            recover_parent(model,item)
        except ValueError:
            yield name
        else:
            raise AssertionError(f"accepted invalid transformation: {name}")
