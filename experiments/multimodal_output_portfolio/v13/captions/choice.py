"""Exact finite output allocation. Planner receives receipts and predicted conditional laws only."""
from dataclasses import dataclass
import numpy as np

CAP=60*1024
GAMMA=2.
# t and a are the unknown text and transcript quality. (i,v) are observed fidelity.
GRID = np.array([(t,a) for t in np.linspace(0,1,9) for a in np.linspace(0,1,7)])


def score(t,a,i,v):
    return .55*(t+a+i+v)/4+.45*t*a*i*v


def atoms(ta,iv):
    t,a=np.asarray(ta).T
    i,v=np.asarray(iv).T
    return np.exp(-GAMMA*score(t[:,None],a[:,None],i,v))


@dataclass(frozen=True)
class Option:
    size: np.ndarray
    risk: np.ndarray
    version: int


@dataclass(frozen=True)
class Pair:
    size: np.ndarray
    risk: np.ndarray
    versions: tuple
    choices: tuple


def bank(vbytes,iv,dub,law,version):
    if law.shape!=(2,len(GRID)) or np.min(law)<-1e-10 or not np.allclose(law.sum(1),1):
        raise ValueError('bad law')
    return Option((dub[:,None]+vbytes).reshape(18),(law@atoms(GRID,iv)).reshape(18),version)


def choose(left,right,cap=CAP,equal=False):
    # List order resolves ties, retaining the current version if a rewrite is indifferent.
    a,b=[np.concatenate([o.size for o in items]) for items in (left,right)]
    u,v=[np.concatenate([o.risk for o in items]) for items in (left,right)]
    if min(a.min(),b.min())<=0 or not all(np.isfinite(x).all() for x in (u,v)):
        raise ValueError('invalid option')
    fit=(a[:,None]+b<=cap)
    if equal:
        fit &= (a[:,None]*2<=cap) & (b*2<=cap)
    cost=np.where(fit,(u[:,None]+v)/2,np.inf)
    i,j=np.unravel_index(cost.argmin(),cost.shape)
    if not np.isfinite(cost[i,j]):
        raise ValueError('infeasible pair')
    return Pair(np.array([a[i],b[j]]),np.array([u[i],v[j]]),
                (left[i//18].version,right[j//18].version),(int(i%18),int(j%18)))


def switch_value(best, other, vbytes,iv,donor_dub,donor_law,weights,cap=CAP,equal=False):
    """Moment reduction per possible commissioned side. One full recourse solve per atom."""
    n=len(donor_dub)
    if donor_law.shape!=(n,2,len(GRID)) or weights.shape!=(n,) or not np.isclose(weights.sum(),1):
        raise ValueError('protocol shape')
    if np.min(weights)<0 or not np.isfinite(donor_law).all():
        raise ValueError('invalid scenario')
    # For a given available residual, take the best compressed form on the other side.
    idx=other.size.argsort()
    prices=other.size[idx]
    costs=np.minimum.accumulate(other.risk[idx])
    spend=(donor_dub[:,:,None]+vbytes).reshape(n,18)
    j=np.searchsorted(prices,cap-spend,side='right')-1
    feasible=(j>=0)
    if equal:
        j=np.minimum(j,np.searchsorted(prices,cap//2,side='right')-1)
        feasible &= (j>=0) & (spend*2<=cap)
    donor_m=(donor_law@atoms(GRID,iv)).reshape(n,18)
    changed=np.where(feasible,(donor_m+costs[j])/2,np.inf).min(1)
    gains=np.maximum(0.,best.risk.mean()-changed)
    return float(gains@weights),gains


def evaluate(truth,iv,versions,choices):
    metrics=[]
    for x,z in enumerate(versions):
        a,k=divmod(choices[x],9)
        metrics.append([truth[x,z,0], truth[x,z,1+a], *iv[x,k],truth[x,z,3]])
    values=np.array(metrics)
    return np.exp(-GAMMA*score(*values[:,:4].T)),values
