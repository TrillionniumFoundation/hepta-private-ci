"""Public dictionaries independent of labels and test outcomes."""
import numpy as np
from scipy.linalg import hadamard

from ..direct_shards.wire import N
from ..model import check


SEED = 318163
COLUMNS = (2,3,4,5,6,7,8,10,11,12,13,14,15,16,17,18,19,20,21,25,26,27,39,40,44)
NAMES = ("history","random","walsh","mixed")
PRIMARY = "history_26"


def axes(name,d):
    check(name in NAMES and 0<=d<=65,"dictionary")
    e = np.zeros((N,d))
    if not d:
        return e
    e[0,0] = 1.
    k = d-1
    if k==0:
        return e
    rng = np.random.default_rng(SEED)
    permutation = rng.permutation(64)
    if name in ("history","random"):
        order = list(COLUMNS)+[j for j in range(1,65) if j not in COLUMNS]
        chosen = order[:k] if name=="history" else 1+permutation[:k]
        e[chosen,np.arange(1,d)] = 1.
    else:
        e[1:65,1:] = hadamard(64)[:,permutation[:k]]/8.
        if name=="mixed":
            e[65:,1:] = hadamard(256)[:,rng.permutation(256)[:k]]/16.
            e[:,1:] /= np.sqrt(2.)
    return e


def basis(anchor,name,d):
    e = axes(name,d)
    x = anchor.astype(float)
    z = x-e@(e.T@x)
    z -= e@(e.T@z)
    norm = float(np.linalg.norm(z))
    active = int(norm>=2.**-30)
    z = z/norm if active else np.zeros_like(x)
    t = np.c_[e,z]
    check(np.max(abs(t.T@t-np.diag([1]*d+[active])))<1e-10,"orthogonality")
    return t,d+active
