"""Local normalized correlations in the same measured global diagonal."""
import numpy as np
from scipy.linalg import cho_factor,cho_solve

from ..direct_shards.wire import N
from ..model import check


METHODS = {"diagonal":(0,0.),"history_half":(65,.5),"history":(65,1.),
           "full_half":(N,.5),"full":(N,1.)}
PRIMARY = "history"


def matrix(a,d,k,rho):
    check(a.ndim==2 and a.shape[1]==N and d.shape==(N,) and np.isfinite(d).all()
          and min(d)>=4 and 0<=rho<=1 and k in (65,N),"data")
    local = a[:,:k]
    norm2 = (local*local).sum(axis=0)
    present = norm2>0
    empirical = d[:k]-4.
    multiplier = np.sqrt(np.divide(empirical,norm2,out=np.zeros(k),where=present))
    scaled = local*multiplier
    gram = rho*(scaled.T@scaled)
    gram.flat[::k+1] += 4.+np.where(present,(1.-rho)*empirical,empirical)
    check(np.allclose(np.diag(gram),d[:k],rtol=1e-11,atol=1e-11),"marginals")
    return gram,int((~present & (empirical>0)).sum())


def factor(a,d,k,rho):
    if not k:
        check(rho==0.,"diagonal")
        return None,0,None
    metric,missing = matrix(a,d,k,rho)
    return cho_factor(metric),missing,metric


def direction(g,d,chol):
    out = -g/d
    if chol is not None:
        k = len(chol[0])
        out[:k] = cho_solve(chol,-g[:k],check_finite=False)
    return out


def lower(metric,d):
    if metric is None:
        return float(min(d))
    k = len(metric)
    minimum = float(np.linalg.eigvalsh(metric)[0])
    if k<N:
        minimum = min(minimum,float(min(d[k:])))
    check(minimum>=4.-1e-8,"eigenvalue floor")
    return minimum
