"""Infer only the 65 binary-coordinate block using public schema and received marginals."""
import numpy as np

from ..direct_line.wire import INIT,PART,value,width
from ..direct_roots.metric import matrix
from ..direct_shards.wire import COUNT,N
from ..model import check


K = 65
PRIMARY = "schema"
SEEDS = (21731,21732,21733)
METHODS = ("full_half","independent",PRIMARY,*(f"shuffle_{n}" for n in SEEDS))


def blocks(name):
    check(name in METHODS,"method")
    if name in ("independent","full_half"):
        return (),np.array([],dtype=int)
    ids = np.arange(K)
    if name.startswith("shuffle_"):
        rng = np.random.default_rng(int(name.split("_")[1]))
        ids[1:] = rng.permutation(ids[1:])
    return tuple(ids[i:i+5] for i in range(9,49,5)),ids[49:57]


def proxy(d,n,groups):
    check(len(d)==K and np.isfinite(d).all() and min(d)>=0 and n>0,"marginals")
    chains,exclusive = groups
    probability = np.minimum(1.,d/n)
    probability[0] = 1.
    mass = float(probability[exclusive].sum())
    if mass>1:
        probability[exclusive] /= mass
    # Start at the outer product of marginals, then impose the within-group joint laws.
    moments = np.outer(probability,probability)
    for chain in chains:
        p = probability[chain]
        moments[np.ix_(chain,chain)] = np.minimum.outer(p,p)
    moments[np.ix_(exclusive,exclusive)] = 0.
    scale = np.sqrt(np.divide(d,probability,out=np.zeros(K),where=probability>0))
    moments *= np.outer(scale,scale)
    moments.flat[::K+1] = d
    return moments,int((d>n).sum()),int(mass>1)


def aggregate(packets,name):
    groups = blocks(name)
    observed = np.zeros((K,K))
    clamped = normalized = 0
    for i in range(1,8):
        n = COUNT.unpack(packets[PART,i])[0]
        diagonal = value(packets[INIT,i][width(8):],8)[:K].astype(float)
        if name=="full_half":
            observed.flat[::K+1] += diagonal
        else:
            block,cut,mass = proxy(diagonal,n,groups)
            observed += block
            clamped += cut
            normalized += mass
    return observed,clamped,normalized


def metric(a,d,packets,name):
    base,missing = matrix(a,d,N,.5)
    if name=="full_half":
        return base,missing,0,0
    estimate,clipped,normalized = aggregate(packets,name)
    estimate.flat[::K+1] = 0.
    base[:K,:K] += .5*estimate
    return base,missing,clipped,normalized
